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
unsigned char p_aim_lock[MAX_PLAYERS];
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
unsigned char p_dash[MAX_PLAYERS];
unsigned char p_dash_cd[MAX_PLAYERS];
unsigned char p_tap_dir[MAX_PLAYERS];
unsigned char p_tap_tmr[MAX_PLAYERS];
unsigned char p_duck[MAX_PLAYERS];
unsigned char p_cloak[MAX_PLAYERS];
unsigned char p_portal_cd[MAX_PLAYERS];

unsigned char stat_kills[MAX_PLAYERS];
unsigned char stat_catches[MAX_PLAYERS];
unsigned char stat_stomps[MAX_PLAYERS];
unsigned char stat_shots[MAX_PLAYERS];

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
unsigned char a_bounce[MAX_ARROWS];

unsigned char br_x[MAX_BRAMBLES];
unsigned char br_y[MAX_BRAMBLES];
unsigned char br_tmr[MAX_BRAMBLES];
unsigned char br_active_cnt = 0;
unsigned char b2_kill_mask = 0;
unsigned char b2_killer[MAX_PLAYERS];

unsigned char gh_active[MAX_GHOSTS];
unsigned char gh_x[MAX_GHOSTS];
unsigned char gh_y[MAX_GHOSTS];

unsigned char tr_alive[MAX_TARGETS];
unsigned char tr_x[MAX_TARGETS];
unsigned char tr_y[MAX_TARGETS];
unsigned char trials_rem = 0;
unsigned char trials_sec = 0;
unsigned char trials_sub = 0;

unsigned char portal_cnt = 0;
unsigned char portal_x[2];
unsigned char portal_y[2];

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

unsigned char game_state = STATE_SPLASH;
unsigned char state_timer = 0;
unsigned char round_num = 1;
unsigned char arena_idx = ARENA_DOJO;
unsigned char arena_opt = 0;     /* 0..5=arena, 6=CYCLE ALL */
unsigned char target_wins = 3;
unsigned char bot_diff = BOT_MEDIUM;
unsigned char turbo_mode = 1;
unsigned char game_mode = MODE_FFA;
unsigned char title_sel = 0;     /* 0 = ADVENTURE MODE, 1 = MULTIPLAYER */
unsigned char mp_mode = MODE_FFA;
unsigned char variant_mode = VAR_CLASSIC;
unsigned char ot_active = 0;
unsigned char music_on = 1;
unsigned char slot_cfg[MAX_PLAYERS] = { SLOT_HUMAN, SLOT_HUMAN, SLOT_OFF, SLOT_OFF };
unsigned char winner_id = 255;
unsigned char frame_cnt = 0;
unsigned char sfx_gate_frame = 0;   /* last frame a low-prio SFX played */
unsigned char shake_tmr = 0;
unsigned char hud_dirty = 1;
unsigned char arena_has_spikes = 0;
unsigned char adv_stage_opt = 0;
unsigned char adv_godmode = 0;
static unsigned char adv_stage_cur = 0;
static unsigned int  adv_total_sec = 0;
static unsigned char adv_total_hits = 0;
unsigned int tile_upd_adr[4];
unsigned char tile_upd_cnt = 0;

unsigned char pad_cur[MAX_PLAYERS];
unsigned char pad_prev[MAX_PLAYERS];
unsigned char pad_trig[MAX_PLAYERS];

static unsigned char trade_tmr = 0;
static unsigned char splash_timer = 0;
unsigned char menu_cursor = 0;
static unsigned char play_sub = 0;
static unsigned char play_sec = 0;
static unsigned char ot_ammo_tmr = 0;
#pragma bss-name (push, "ZEROPAGE")
unsigned char adv_ext_mask;
static unsigned char u_dash_len;
static signed char u_accel, u_maxvx, u_neg_maxvx;
static unsigned char ua_old_x, ua_old_y, ua_max_a, ua_is_teams, ua_fly_seen;
#pragma bss-name (pop)
/* VRAM update buffer lives in WRAM (ADV_BSS) to keep main-RAM BSS small. */
#pragma bss-name (push, "ADV_BSS")
unsigned char vram_buf[96];
/* Adventure VRAM publish/ack pair (WRAM, ADV_BSS): adv_step_b1 bumps pub
   with every new vram unit it hands to the NMI; the NMI copies pub to ack
   after a successful flush. While ack != pub the previous unit is still
   unapplied, so the streamer must not advance (else unapplied rows would
   go stale on screen). */
unsigned char adv_vram_seq;
unsigned char adv_vram_ack;
#pragma bss-name (pop)
static const unsigned char bit_mask[4] = { 1, 2, 4, 8 };

/* Palettes */
static const unsigned char palette_splash[16] = {
    0x30, 0x16, 0x12, 0x0F,
    0x30, 0x16, 0x12, 0x0F,
    0x30, 0x16, 0x12, 0x0F,
    0x30, 0x16, 0x12, 0x0F
};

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

void spawn_particle(unsigned char x, unsigned char y, unsigned char tile, unsigned char pal) {
    zp_sx = x; zp_sy = y; zp_st = tile; zp_sa = pal;
    fast_particle();
}

static void bank0_sfx(unsigned char id) {
    mmc1_set_bank(0);
    sfx_trigger_b0(id);
}

static void bank0_bgm(unsigned char track) {
    mmc1_set_bank(0);
    bgm_start_b0(music_on ? track : BGM_OFF);
}

static void audio_frame(void) {
    unsigned char mb;
    mmc1_set_bank(0);
    mb = sfx_pre_b0();
    if (mb) {
        mmc1_set_bank(mb);
        if (mb == 7) music_step_b7();
        else if (mb == 8) music_step_b8();
        else music_step_b9();
        mmc1_set_bank(0);
        bgm_apply_b0();
    }
}

void audio_pump_fixed(void) {
    unsigned char back;
    if (!bgm_pumping || nmi_last == nmi_cnt) return;
    back = mmc1_bank;
    do {
        nmi_last++;
        audio_frame();
    } while (nmi_last != nmi_cnt);
    mmc1_set_bank(back);
}

static void bgm_pump_begin(void) {
    if (game_mode == MODE_ADVENTURE && music_on) {
        nmi_last = nmi_cnt;
        bgm_pumping = 1;
        audio_frame();
    }
}

static void prep_banner_b0(void) {
    adv_sp_idx = 0;
    set_vram_update(NULL);
    ppu_off();
    audio_pump_fixed();
    mmc1_set_bank(0);
}

static void adv_arm_split(void) {
    unsigned int sx = (unsigned int)adv.cam_x;
    unsigned char n = (unsigned char)((adv_sp_idx & 1) ^ 1);
    if (game_state == STATE_PLAY && (shake_tmr & 2)) {
        sx = (sx >= adv.boss_cam_x) ? (sx - 2) : (sx + 2);
    }
    adv_sp_x[n] = (unsigned char)sx;
    adv_sp_c[n] = (unsigned char)((sx >> 8) & 1);
    adv_sp_idx = (unsigned char)(0x80 | n);
}

static void prep_adv_end_banner_b0(void) {
    oam_clear();
    prep_banner_b0();
    adv_clear_arena_nt_b0();
}

static void break_cracked_at(unsigned char px, unsigned char py, unsigned char with_sfx) {
    unsigned char col, row;
    unsigned int off;
    if (py < ARENA_Y_TOP || py >= 232) return;
    col = px >> 3;
    row = (py - ARENA_Y_TOP) >> 3;
    off = ((unsigned int)row << 5) + col;
    if (arena_map[off] != COL_CRACKED) return;
    arena_map[off] = COL_EMPTY;
    if (tile_upd_cnt < 4) {
        tile_upd_adr[tile_upd_cnt++] = NTADR_A(col, row + ARENA_ROW_OFF);
    }
    hud_dirty |= 0x80;
    SPAWN_PARTICLE((col << 3), (row << 3) + ARENA_Y_TOP, SPR_PUFF_S, 1);
    if (with_sfx) bank0_sfx(SFX_BREAK);
}

static void kill_player_by(unsigned char idx, signed char killer) {
    if (game_mode == MODE_RANGE) return;
    if (!p_alive[idx] || p_invuln[idx] > 0) return;
    if (p_shield[idx]) {
        /* TowerFall Mirror Shield absorbs 1 lethal hit and grants brief invulnerability */
        p_shield[idx] = 0;
        p_invuln[idx] = 28;
        if (p_py[idx] >= 184) p_vy[idx] = -44;
        shake_tmr = 6;
        SPAWN_PARTICLE(p_px[idx] + 2, p_py[idx] + 2, SPR_CATCH2, idx);
        SPAWN_PARTICLE(p_px[idx] + 2, p_py[idx] + 2, SPR_SPARK, idx);
        bank0_sfx(SFX_SHIELD);
        return;
    }
    if (killer >= 0 && killer < MAX_PLAYERS && (unsigned char)killer != idx) {
        INC_U8(stat_kills, (unsigned char)killer);
    }
    mmc1_set_bank(2);
    drop_quiver_arrows_b2(idx);
    p_alive[idx] = 0;
    p_draw[idx] = 0;
    p_duck[idx] = 0;
    p_cloak[idx] = 0;
    shake_tmr = 10;
    hud_dirty |= bit_mask[idx];
    puff_x[idx] = p_px[idx] + 6;
    puff_y[idx] = p_py[idx] + 5;
    puff_pal[idx] = 0;
    puff_tmr[idx] = PUFF_FRAMES;
    bank0_sfx(SFX_DEATH);
}

static void kill_player(unsigned char idx) {
    kill_player_by(idx, -1);
}

static void detonate_bomb(unsigned char bx, unsigned char by, unsigned char owner) {
    unsigned char k, mask;
    mmc1_set_bank(10);
    mask = bomb_detonate_b10(bx, by);
    bank0_sfx(SFX_BOMB);
    if (mask) {
        for (k = 0; k < MAX_PLAYERS; k++) {
            if (mask & bit_mask[k]) kill_player_by(k, (signed char)owner);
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

static const signed char dir_vx_turbo[8] = { 72,  51,   0, -51, -72, -51,  0, 51 };
static const signed char dir_vy_turbo[8] = {  0, -51, -72, -51,   0,  51, 72, 51 };
static const signed char dir_vx_bolt[8]  = { 84,  59,   0, -59, -84, -59,  0, 59 };
static const signed char dir_vy_bolt[8]  = {  0, -59, -84, -59,   0,  59, 84, 59 };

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
    INC_U8(stat_shots, owner);
    hud_dirty |= bit_mask[owner];

    if (p_spec_cnt[owner] > 0) {
        kind = p_arrtype[owner];
        if (game_mode != MODE_RANGE) {
            DEC_U8(p_spec_cnt, owner);
            if (p_spec_cnt[owner] == 0) p_arrtype[owner] = ARR_NORMAL;
        }
    }

    sx = p_px[owner] + (PLR_W >> 1);
    sy = p_py[owner] + (PLR_H >> 1) - 1;

    a_state[best] = ARROW_FLYING;
    a_px[best] = sx;
    a_py[best] = sy;
    a_subx[best] = 0;
    a_suby[best] = 0;
    if (kind == ARR_BOLT || kind == ARR_LASER) {
        a_vx[best] = dir_vx_bolt[d];
        a_vy[best] = dir_vy_bolt[d];
    } else if (turbo_mode) {
        a_vx[best] = dir_vx_turbo[d];
        a_vy[best] = dir_vy_turbo[d];
    } else {
        a_vx[best] = dir_vx[d];
        a_vy[best] = dir_vy[d];
    }
    a_owner[best] = owner;
    a_grace[best] = ARROW_GRACE;
    a_dir[best] = d;
    a_age[best] = 0;
    a_kind[best] = kind;
    a_bounce[best] = (kind == ARR_LASER || kind == ARR_DRILL) ? 3 : 0;

    bank0_sfx(SFX_SHOOT);
}

#define u_i zp_i
#define u_px   zp_px
#define u_py   zp_py
#define u_subx zp_subx
#define u_suby zp_suby
#define u_vx   zp_vx
#define u_vy   zp_vy
#pragma bss-name (push, "ZEROPAGE")
static unsigned char u_j, u_pad, u_trig, u_prev_b, u_gnd, u_wall, u_draw, u_dash, u_duck, u_kind;
static unsigned char u_xl, u_xr, u_yt, u_yb, u_c1, u_c2, u_t;
#pragma bss-name (pop)

static unsigned char __fastcall__ solid_wall_at(unsigned char wx) {
    zp_sx = wx;
    zp_sy = u_yt;
    if (fast_col() >= COL_SOLID) return 1;
    zp_sy = u_yb;
    return (fast_col() >= COL_SOLID);
}

void update_players(void) {
    u_accel = turbo_mode ? 7 : MOVE_ACCEL;
    u_maxvx = turbo_mode ? 32 : MAX_RUN_VX;
    u_neg_maxvx = turbo_mode ? -32 : -MAX_RUN_VX;
    u_dash_len = turbo_mode ? 18 : 28;
    for (u_i = 0; u_i < MAX_PLAYERS; u_i++) {
        if (!p_active[u_i] || !p_alive[u_i]) continue;

        u_pad = pad_cur[u_i];
        u_trig = pad_trig[u_i];
        u_gnd = p_ground[u_i];
        u_draw = p_draw[u_i];

        fast_dec_timers();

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
                SPAWN_PARTICLE(u_px + 2, u_py + 2, SPR_CATCH1, u_i);
            }
        }
        if (u_draw && !(u_pad & PAD_B)) {
            u_draw = 0;
            if (u_gnd && p_active[u_i] == SLOT_HUMAN && (u_pad & 0xF0)) p_aim_lock[u_i] = 1;
            fire_arrow(u_i);
        }
        if (p_aim_lock[u_i]) {
            if (!(u_pad & 0xF0)) p_aim_lock[u_i] = 0;
            else if (u_gnd && !u_draw) u_pad &= 0x0F;
        }

        /* Double-tap Left/Right -> Turbo Dash (dash-cancels bow draw & opens catch!) */
        u_dash = p_dash[u_i];
        if (u_trig & (PAD_LEFT | PAD_RIGHT)) {
            u_t = (u_trig & PAD_LEFT) ? 1 : 2;
            if (p_tap_dir[u_i] == u_t && p_tap_tmr[u_i] > 0 && p_dash_cd[u_i] == 0) {
                u_draw = 0;
                p_aim_lock[u_i] = 0;
                u_dash = DASH_FRAMES;
                p_dash[u_i] = DASH_FRAMES;
                p_catch[u_i] = CATCH_FRAMES;
                p_dash_cd[u_i] = u_dash_len;
                p_tap_tmr[u_i] = 0;
                u_vx = (u_t == 1) ? -DASH_VX : DASH_VX;
                u_vy = 0;
                p_facing[u_i] = (u_t == 1) ? 1 : 0;
                SPAWN_PARTICLE(u_px + 2, u_py + 4, SPR_PUFF_S, u_i);
                bank0_sfx(SFX_DASH);
            } else {
                p_tap_dir[u_i] = u_t;
                p_tap_tmr[u_i] = DASH_TAP_WIN;
            }
        }

        /* Crouch / Duck when grounded and holding Down */
        u_duck = (u_gnd && (u_pad & PAD_DOWN) && u_dash == 0 && !u_draw) ? 1 : 0;
        p_duck[u_i] = u_duck;

        /* Horizontal acceleration (or active Turbo Dash velocity lock) */
        if (u_dash > 0) {
            u_vx = p_facing[u_i] ? -DASH_VX : DASH_VX;
            if (u_dash == 4) {
                SPAWN_PARTICLE(u_px + 2, u_py + 5, SPR_SPARK, u_i);
            }
        } else if ((u_draw && u_gnd) || u_duck) {
            goto mp_decel;
        } else if (u_pad & PAD_LEFT) {
            u_vx -= u_accel;
            if (u_vx < u_neg_maxvx) u_vx = u_neg_maxvx;
        } else if (u_pad & PAD_RIGHT) {
            u_vx += u_accel;
            if (u_vx > u_maxvx) u_vx = u_maxvx;
        } else {
mp_decel:
            if (u_vx > MOVE_DECEL) u_vx -= MOVE_DECEL;
            else if (u_vx < -MOVE_DECEL) u_vx += MOVE_DECEL;
            else u_vx = 0;
        }

        /* X movement via fast 6502 4.4 + wall collision */
        if (u_vx != 0) fast_move_x();
        u_wall = 0;

        u_xl = u_px;
        u_xr = u_px; u_xr += (PLR_W - 1);
        u_yt = u_py; u_yt += 2;
        u_yb = u_py; u_yb += (PLR_H - 2);

        if (u_vx > 0) {
            if (solid_wall_at(u_xr)) {
                u_px = (unsigned char)(u_xr & 0xF8);
                u_px -= PLR_W;
                u_subx = 15;
                u_vx = 0;
                if (!u_gnd) u_wall = 2;
            }
        } else if (u_vx < 0) {
            if (solid_wall_at(u_xl)) {
                u_px = (unsigned char)(u_xl & 0xF8);
                u_px += 8;
                u_subx = 0;
                u_vx = 0;
                if (!u_gnd) u_wall = 1;
            }
        }
        if (!u_gnd && u_wall == 0) {
            if ((u_pad & PAD_LEFT) && solid_wall_at((unsigned char)(u_px - 1))) {
                u_wall = 1;
                u_vx = 0;
                u_subx = 0;
            } else if ((u_pad & PAD_RIGHT) && solid_wall_at((unsigned char)(u_px + PLR_W))) {
                u_wall = 2;
                u_vx = 0;
                u_subx = 15;
            }
        }

        /* Coyote time & Jump buffering */
        if (u_gnd) p_coyote[u_i] = COYOTE_FRAMES;
        else DEC_U8(p_coyote, u_i);

        if (u_trig & PAD_A) {
            if ((u_pad & PAD_DOWN) && u_gnd) {
                u_t = u_px; u_t += (PLR_W >> 1);
                u_c1 = u_py; u_c1 += (PLR_H + 1);
                if (FAST_COL(u_t, u_c1) == COL_ONEWAY) {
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

        /* Jump / Hyper-Jump / Wall-Jump / Wings Double-Jump */
        if (u_gnd || u_wall != 0) p_airjump[u_i] = 1;
        if (p_jbuf[u_i] > 0) {
            if (p_coyote[u_i] > 0) {
                if (u_dash > 0) {
                    u_dash = 0;
                    p_dash[u_i] = 0;
                    u_vx = p_facing[u_i] ? -DASH_VX : DASH_VX;
                    SPAWN_PARTICLE(u_px + 2, u_py + 8, SPR_SPARK, u_i);
                }
                u_vy = JUMP_VY;
                u_gnd = 0;
                p_coyote[u_i] = 0;
                p_jbuf[u_i] = 0;
                SPAWN_PARTICLE(u_px + 2, u_py + 10, SPR_PUFF_S, u_i);
                bank0_sfx(SFX_JUMP);
            } else {
                if (u_wall == 0 && !u_gnd) {
                    if (solid_wall_at((unsigned char)(u_px - 3))) u_wall = 1;
                    else if (solid_wall_at((unsigned char)(u_px + PLR_W + 2))) u_wall = 2;
                }
                if (u_wall != 0) {
                    u_dash = 0;
                    p_dash[u_i] = 0;
                    u_vy = WALL_JUMP_VY;
                    if ((u_wall == 1 && ((u_pad & PAD_LEFT) || ((u_pad & PAD_UP) && !(u_pad & PAD_RIGHT)))) ||
                        (u_wall == 2 && ((u_pad & PAD_RIGHT) || ((u_pad & PAD_UP) && !(u_pad & PAD_LEFT))))) {
                        u_vx = (u_wall == 1) ? 10 : -10;
                    } else {
                        u_vx = (u_wall == 1) ? WALL_JUMP_VX : -WALL_JUMP_VX;
                        p_facing[u_i] = (u_wall == 1) ? 0 : 1;
                    }
                    p_jbuf[u_i] = 0;
                    SPAWN_PARTICLE(u_px + 2, u_py + 6, SPR_PUFF_S, u_i);
                    bank0_sfx(SFX_JUMP);
                    u_wall = 0;
                } else if (p_wings[u_i] && p_airjump[u_i]) {
                    p_airjump[u_i] = 0;
                    u_vy = JUMP_VY;
                    p_jbuf[u_i] = 0;
                    SPAWN_PARTICLE(u_px + 2, u_py + 10, SPR_CATCH1, u_i);
                    bank0_sfx(SFX_JUMP);
                }
            }
        }

        /* Variable jump cut */
        if (u_vy < -22 && !(u_pad & PAD_A)) u_vy = -22;

        /* Gravity & Wall-slide clamp (zero gravity during Turbo Dash!) */
        if (u_dash > 0) {
            u_vy = 0;
        } else {
            u_vy += GRAVITY;
            if (u_wall != 0 && u_vy > 0) {
                if (u_vy > WALL_SLIDE_VY) u_vy = WALL_SLIDE_VY;
                if (((frame_cnt + u_i) & 7) == 0) {
                    SPAWN_PARTICLE((u_wall == 1) ? (unsigned char)(u_px - 2) : (unsigned char)(u_px + PLR_W - 4), u_py + 4, SPR_PUFF_S, u_i);
                    if (p_active[u_i] == SLOT_HUMAN) bank0_sfx(SFX_SLIDE);
                }
            } else if (u_vy > MAX_FALL_VY) {
                u_vy = MAX_FALL_VY;
            }
        }

        /* Y movement via fast 6502 4.4 + wrap + vertical collision */
        u_prev_b = u_py; u_prev_b += PLR_H;
        fast_move_y();
        u_gnd = 0;

        u_xl = u_px; u_xl += 1;
        u_xr = u_px; u_xr += (PLR_W - 2);

        if (u_vy < 0) {
            if (FAST_COL(u_xl, u_py) >= COL_SOLID || FAST_COL_SAMEY(u_xr) >= COL_SOLID) {
                u_py -= ARENA_Y_TOP;
                u_py &= 0xF8;
                u_py += (ARENA_Y_TOP + 8);
                u_suby = 0;
                u_vy = 0;
            }
        } else {
            u_yb = u_py; u_yb += PLR_H;
            u_c1 = FAST_COL(u_xl, u_yb);
            if (u_c1 >= COL_SOLID) {
                u_t = 1;
            } else {
                u_c2 = FAST_COL_SAMEY(u_xr);
                u_t = (u_c2 >= COL_SOLID);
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

        /* Portal teleport check using cached coordinates (no loop or FAST_COL lookup) */
        if (portal_cnt == 2 && p_portal_cd[u_i] == 0) {
            u_c1 = u_py + 7;
            if (ABS_DIFF_LT(u_c1, portal_y[0], 7) && ABS_DIFF_LT(u_px + 6, portal_x[0], 7)) {
                u_t = 1;
            } else if (ABS_DIFF_LT(u_c1, portal_y[1], 7) && ABS_DIFF_LT(u_px + 6, portal_x[1], 7)) {
                u_t = 0;
            } else {
                u_t = 255;
            }
            if (u_t < 2) {
                u_px = portal_x[u_t] - 6;
                u_py = portal_y[u_t] - 7;
                p_portal_cd[u_i] = 28;
                SPAWN_PARTICLE(u_px + 2, u_py + 2, SPR_CATCH2, u_i);
                bank0_sfx(SFX_PORTAL);
            }
        }

        /* Store back before hazard/stomp checks */
        fast_plr_save();
        p_ground[u_i] = u_gnd;
        p_wall[u_i] = u_wall;
        p_draw[u_i] = u_draw;

        /* Hazard checks (only when vulnerable) */
        if (p_invuln[u_i] == 0) {
            if (arena_has_spikes && (u_py >= 184 || u_py < 34)) {
                u_xl = u_px; u_xl += 3;
                u_xr = u_px; u_xr += (PLR_W - 4);
                u_yb = u_py; u_yb += (PLR_H - 2);
                if (FAST_COL(u_xl, u_yb) == COL_SPIKE ||
                    FAST_COL_SAMEY(u_xr) == COL_SPIKE) {
                    kill_player(u_i);
                    continue;
                }
                u_xl = u_px; u_xl += (PLR_W >> 1);
                u_yt = u_py; u_yt += 3;
                if (FAST_COL(u_xl, u_yt) == COL_SPIKE) {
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

        /* Headstomp check (skip teammate in 2v2 Teams mode) */
        if (u_vy > 10) {
            u_yb = u_py; u_yb += PLR_H;
            for (u_j = 0; u_j < MAX_PLAYERS; u_j++) {
                if (u_j != u_i && p_alive[u_j] && p_invuln[u_j] == 0) {
                    if (game_mode == MODE_TEAMS && ((u_j ^ u_i) & 1) == 0) continue;
                    u_c1 = u_px; u_c1 -= p_px[u_j]; u_c1 += 10;
                    if (u_c1 < 21) {
                        u_c2 = p_py[u_j];
                        u_t = u_c2; u_t += 7;
                        if (u_yb >= u_c2 && u_yb <= u_t) {
                            p_vy[u_i] = -44;
                            p_dash_cd[u_i] = 0;
                            INC_U8(stat_stomps, u_i);
                            kill_player_by(u_j, (signed char)u_i);
                        }
                    }
                }
            }
        }

        INC_U8(p_anim, u_i);
    }
}

void update_arrows(void) {
    ua_max_a = (variant_mode == VAR_ONESHOT) ? 1 : MAX_AMMO;
    ua_is_teams = (game_mode == MODE_TEAMS) ? 1 : 0;
    ua_fly_seen = 0;
    u_c2 = 0;
    for (u_j = 0; u_j < MAX_PLAYERS; u_j++) {
        if (p_alive[u_j] && p_ammo[u_j] < ua_max_a) { u_c2 = 1; break; }
    }

    for (u_i = 0; u_i < MAX_ARROWS; u_i++) {
        u_t = a_state[u_i];
        if (u_t == ARROW_FREE) continue;

        if (u_t == ARROW_STUCK) {
            u_c1 = a_age[u_i];
            if (u_c1 != 255) a_age[u_i] = u_c1 + 1;
            /* TowerFall Bomb Arrow: stick to wall and tick down 7 frames before detonating */
            if (a_kind[u_i] == ARR_BOMB) {
                if (u_c1 >= 6) {
                    a_state[u_i] = ARROW_FREE;
                    a_kind[u_i] = ARR_NORMAL;
                    detonate_bomb(a_px[u_i], a_py[u_i], a_owner[u_i]);
                }
                continue;
            }
            if (!u_c2 || ((u_i ^ frame_cnt) & 3)) continue;
            zp_px = a_px[u_i];
            zp_py = a_py[u_i];
            u_j = fast_arrow_pickup();
            if (u_j < MAX_PLAYERS && p_ammo[u_j] < ua_max_a) {
                INC_U8(p_ammo, u_j);
                a_state[u_i] = ARROW_FREE;
                hud_dirty |= bit_mask[u_j];
                SPAWN_PARTICLE(zp_px - 3, zp_py - 3, SPR_SPARK, u_j);
                bank0_sfx(SFX_PICKUP);
            }
            continue;
        }

        /* ARROW_FLYING: 6502 load + grace + age + gravity + dir + 4.4 move all in one call */
        u_kind = a_kind[u_i];
        if (u_kind == ARR_LASER) {
            ua_old_x = a_px[u_i];
            ua_old_y = a_py[u_i];
        }
        fast_arrow_load();

        /* Mid-air arrow-vs-arrow clash check */
        if (ua_fly_seen) {
            u_j = fast_arrow_clash();
            if (u_j < MAX_ARROWS) {
                zp_vx = -zp_vx;
                zp_vy = -zp_vy;
                a_vx[u_i] = zp_vx;
                a_vx[u_j] = -a_vx[u_j];
                a_vy[u_i] = zp_vy;
                a_vy[u_j] = -a_vy[u_j];
                a_dir[u_i] = (a_dir[u_i] + 4) & 7;
                a_dir[u_j] = (a_dir[u_j] + 4) & 7;
                a_grace[u_i] = 4;
                a_grace[u_j] = 4;
                SPAWN_PARTICLE(zp_px - 3, zp_py - 3, SPR_SPARK, 3);
                bank0_sfx(SFX_CLANG);
            }
        }
        ua_fly_seen = 1;

        u_j = fast_arrow_hit();
        if (u_j < MAX_PLAYERS) {
            if (p_catch[u_j] > 0 && p_ammo[u_j] < ua_max_a) {
                INC_U8(p_ammo, u_j);
                INC_U8(stat_catches, u_j);
                p_dash_cd[u_j] = 0;
                /* Parry turns caught arrows into high-speed Turbo Counter-Arrows (preserves Bomb) */
                p_arrtype[u_j] = (u_kind == ARR_BOMB) ? ARR_BOMB : ARR_BOLT;
                if (p_spec_cnt[u_j] < ua_max_a) INC_U8(p_spec_cnt, u_j);
                a_state[u_i] = ARROW_FREE;
                hud_dirty |= bit_mask[u_j];
                SPAWN_PARTICLE(zp_px - 4, zp_py - 4, SPR_CATCH2, u_j);
                SPAWN_PARTICLE(zp_px - 4, zp_py - 4, SPR_SPARK, u_j);
                bank0_sfx(SFX_CATCH);
                continue;
            }
            if (!(ua_is_teams && !((zp_st ^ u_j) & 1) && u_j != zp_st)) {
                a_state[u_i] = ARROW_FREE;
                if (u_kind == ARR_BOMB) {
                    detonate_bomb(zp_px, zp_py, zp_st);
                } else {
                    if (u_kind == ARR_BOLT) arrow_vfx(VFX_BOLT);
                    else if (u_kind == ARR_LASER) arrow_vfx(VFX_PRISM_SHAT);
                    kill_player_by(u_j, (signed char)zp_st);
                }
                continue;
            }
        }

        u_c1 = fast_col_arrow();
        if (u_c1 == COL_EMPTY && u_kind != ARR_DRILL) {
            fast_arrow_save();
            continue;
        }
        if (u_c1 >= COL_ONEWAY) {
            if (u_kind == ARR_DRILL && a_bounce[u_i] > 0 && u_c1 >= COL_SOLID &&
                zp_px >= 10 && zp_px < 246 && zp_py >= 34 && zp_py < 222) {
                if (a_bounce[u_i] == 3) {
                    a_bounce[u_i] = 2;
                    arrow_vfx(VFX_DRILL_BORE);
                    bank0_sfx(SFX_BREAK);
                }
                fast_arrow_save();
                continue;
            }
            if (u_c1 >= COL_SOLID || u_c1 == COL_SPIKE ||
                (zp_vy > 0 && ((u_t = zp_py, u_t -= ARENA_Y_TOP, u_t & 7) <= 3))) {
                if (u_kind != ARR_NORMAL) {
                    if (u_kind == ARR_BOMB) {
                        /* Stick to wall & tick down with sizzling fuse before detonating */
                        a_state[u_i] = ARROW_STUCK;
                        a_age[u_i] = 0;
                        a_vx[u_i] = 0;
                        a_vy[u_i] = 0;
                        bank0_sfx(SFX_STICK);
                        fast_arrow_save();
                        continue;
                    }
                    if (u_kind == ARR_LASER && a_bounce[u_i] > 0 && u_c1 >= COL_SOLID) {
                        a_bounce[u_i]--;
                        u_t = 0;
                        /* Probe bounce axes before clearing COL_CRACKED so normals stay intact */
                        if (FAST_COL(ua_old_x, zp_py) < COL_SOLID) { a_vx[u_i] = -zp_vx; u_t = 1; }
                        if (FAST_COL(zp_px, ua_old_y) < COL_SOLID) { a_vy[u_i] = -zp_vy; u_t |= 2; }
                        if (u_t == 0) { a_vx[u_i] = -zp_vx; a_vy[u_i] = -zp_vy; }
                        if (u_c1 == COL_CRACKED) break_cracked_at(zp_px, zp_py, 0);
                        zp_px = ua_old_x;
                        zp_py = ua_old_y;
                        if (a_vy[u_i] < -24)      a_dir[u_i] = (a_vx[u_i] > 24) ? DIR_NE : ((a_vx[u_i] < -24) ? DIR_NW : DIR_N);
                        else if (a_vy[u_i] > 24)  a_dir[u_i] = (a_vx[u_i] > 24) ? DIR_SE : ((a_vx[u_i] < -24) ? DIR_SW : DIR_S);
                        else                      a_dir[u_i] = (a_vx[u_i] >= 0) ? DIR_E : DIR_W;
                        arrow_vfx(VFX_PRISM_BOUNCE);
                        bank0_sfx(SFX_CLANG);
                        fast_arrow_save();
                        continue;
                    }
                    if (u_kind == ARR_BRAMBLE) {
                        mmc1_set_bank(10);
                        spawn_bramble_b10(zp_px - 3, zp_py - 3, a_owner[u_i]);
                        a_kind[u_i] = ARR_NORMAL;
                    } else if (u_kind == ARR_BOLT) {
                        /* TowerFall Bolt Arrow: electric wall-zap surge zaps nearby foes */
                        arrow_vfx(VFX_BOLT);
                        mmc1_set_bank(10);
                        u_t = bolt_zap_b10(zp_px, zp_py, a_owner[u_i], a_age[u_i], ua_is_teams);
                        if (u_t) {
                            for (u_j = 0; u_j < MAX_PLAYERS; u_j++) {
                                if (u_t & bit_mask[u_j]) kill_player_by(u_j, (signed char)a_owner[u_i]);
                            }
                        }
                    } else if (u_kind == ARR_LASER) {
                        arrow_vfx(VFX_PRISM_SHAT);
                    }
                }
                if (u_c1 == COL_CRACKED) {
                    break_cracked_at(zp_px, zp_py, 1);
                }
                if (zp_vx > 0) zp_px -= 2; else if (zp_vx < 0) zp_px += 2;
                if (zp_vy > 0) zp_py -= 2; else if (zp_vy < 0) zp_py += 2;
                a_state[u_i] = ARROW_STUCK;
                a_age[u_i] = 0;
                a_vx[u_i] = 0;
                a_vy[u_i] = 0;
                SPAWN_PARTICLE(zp_px - 4, zp_py - 4, SPR_PUFF_S, a_owner[u_i]);
                bank0_sfx(SFX_STICK);
            }
        } else {
            if (u_kind == ARR_DRILL && a_bounce[u_i] == 2) {
                a_bounce[u_i] = 0;
                arrow_vfx(VFX_DRILL_BORE);
                bank0_sfx(SFX_BREAK);
            }
            if (u_c1 == COL_PORTAL && portal_cnt == 2) {
                u_t = (ABS_DIFF_LT(zp_px, portal_x[0], 10) && ABS_DIFF_LT(zp_py, portal_y[0], 10)) ? 1 : 0;
                zp_px = portal_x[u_t] + ((zp_vx > 0) ? 7 : ((zp_vx < 0) ? -7 : 0));
                zp_py = portal_y[u_t] + ((zp_vy > 0) ? 7 : ((zp_vy < 0) ? -7 : 0));
                SPAWN_PARTICLE(zp_px - 3, zp_py - 3, SPR_CATCH2, a_owner[u_i]);
                bank0_sfx(SFX_PORTAL);
            }
        }

        fast_arrow_save();
    }
}


static void render_sprites(void) {
    mmc1_set_bank(2);
    render_sprites_b2();
}

static char round_rbuf[16];

static void fmt_num_rbuf(unsigned char n) {
    unsigned char tens = 0;
    while (n >= 10) { n -= 10; tens++; }
    if (tens) {
        round_rbuf[6] = (char)('0' + tens);
        round_rbuf[7] = (char)('0' + n);
        round_rbuf[8] = '\0';
    } else {
        round_rbuf[6] = (char)('0' + n);
        round_rbuf[7] = '\0';
    }
}

static void start_round(void) {
    char sname[20];
    adv_sp_idx = 0;
    /* Keep stage music pumping at 60Hz across Zone 0 -> Zone 1 wraps before
       ppu_off() waits for NMI; hard-silence APU for new stages/arenas. */
    mmc1_set_bank(0);
    bgm_prepare_load_b0(adv_stage_cur);
    audio_pump_fixed();
    ppu_off();
    audio_pump_fixed();
    set_vram_update(NULL);
    game_state = STATE_ROUND_IN;
    /* adv_bg_pal_b0 lives in BANK0 (still mapped after audio_pump_fixed). */
    pal_bg((game_mode == MODE_ADVENTURE) ? adv_bg_pal_b0(adv_stage_cur) : bg_pal);
    if (game_mode == MODE_ADVENTURE) {
        const char *sp;
        unsigned char k = 0;
        mmc1_set_bank(2);
        adv_load_stage_b2(adv_stage_cur);
        adv_draw_init_vram_b2();
        mmc1_set_bank(0);
        /* Stage names live in BANK0 (BANK2 rodata is full). */
        sp = adv_stage_name_b0(adv.stage);
        while (sp[k] && k < 19) { sname[k] = sp[k]; k++; }
        sname[k] = '\0';
        /* Draw the unified 2-Row Midnight HUD on ALL stages (flat -> $2000, tall -> $2800). */
        draw_hud_static_b0();
        round_rbuf[0] = 'S'; round_rbuf[1] = 'T'; round_rbuf[2] = 'A'; round_rbuf[3] = 'G'; round_rbuf[4] = 'E'; round_rbuf[5] = ' ';
        fmt_num_rbuf((unsigned char)(adv.stage + 1));
        draw_banner_b0(round_rbuf, sname);
    } else {
        mmc1_set_bank(0);
        draw_hud_static_b0();
        bank_arena_load(arena_idx);
        if (game_mode == MODE_RANGE) {
            draw_range_banner_b0();
        } else {
            round_rbuf[0] = 'R'; round_rbuf[1] = 'O'; round_rbuf[2] = 'U'; round_rbuf[3] = 'N'; round_rbuf[4] = 'D'; round_rbuf[5] = ' ';
            fmt_num_rbuf(round_num);
            {
                char aname[20];
                bank_arena_name(arena_idx, aname, sizeof(aname));
                draw_banner_b0(round_rbuf, aname);
            }
        }
    }
    tile_upd_cnt = 0;
    hud_dirty = (game_mode == MODE_ADVENTURE) ? 0 : ((game_mode == MODE_RANGE) ? 0x41 : 0x0F);
    /* Fresh view, nothing pending: the NMI ack pair restarts unconfirmed. */
    adv_vram_seq = 0;
    adv_vram_ack = 0;
    adv_pup_dlg = 0;
    trade_tmr = 0;
    shake_tmr = 0;
    ot_active = 0;
    play_sub = 0;
    play_sec = 0;
    ot_ammo_tmr = 0;
    pal_col(14, 0x27);
    state_timer = turbo_mode ? 34 : 50;
    audio_pump_fixed();
    ppu_on_all();
    refresh_hud_vram_b0();
    bgm_start_round_b0();
}

static void clear_banner_reload_arena(void) {
    bgm_pump_begin();
    ppu_off();
    audio_pump_fixed();
    set_vram_update(NULL);
    /* Full view redraw: nothing pending anymore. */
    adv_vram_seq = 0;
    adv_vram_ack = 0;
    /* BANK0 table: map explicitly (see start_round). */
    mmc1_set_bank(0);
    pal_bg((game_mode == MODE_ADVENTURE) ? adv_bg_pal_b0(adv_stage_cur) : bg_pal);
    if (game_mode == MODE_ADVENTURE) {
        mmc1_set_bank(2);
        adv_restore_view_vram_b2();
        if (adv.rows <= 26) adv_arm_split();
        else adv_sp_idx = 0x40;
    } else {
        bank_arena_restore(arena_idx);
    }
    audio_pump_fixed();
    ppu_on_all();
    bgm_pumping = 0;
}

static void start_match(void) {
    unsigned char i, cnt = 0;
    for (i = 0; i < MAX_PLAYERS; i++) {
        p_wins[i] = 0;
        stat_kills[i] = 0;
        stat_catches[i] = 0;
        stat_stomps[i] = 0;
        stat_shots[i] = 0;
        if (slot_cfg[i] != SLOT_OFF) cnt++;
    }
    if (game_mode != MODE_TRIALS && game_mode != MODE_ADVENTURE && game_mode != MODE_RANGE && cnt < 2) {
        if (slot_cfg[0] == SLOT_OFF) slot_cfg[0] = SLOT_HUMAN;
        if (slot_cfg[1] == SLOT_OFF) slot_cfg[1] = SLOT_CPU;
    }
    if (game_mode == MODE_TEAMS) {
        if (slot_cfg[0] == SLOT_OFF && slot_cfg[2] == SLOT_OFF) slot_cfg[0] = SLOT_HUMAN;
        if (slot_cfg[1] == SLOT_OFF && slot_cfg[3] == SLOT_OFF) slot_cfg[1] = SLOT_CPU;
    }
    round_num = 1;
    adv_stage_cur = adv_stage_opt;
    adv_zone_cur = 0;
    adv_cp_active = 0;
    adv_cp_zone = 0;
    adv_total_hits = 0;
    adv_total_sec = 0;
    adv_seen_pups = 0;
    arena_idx = (game_mode == MODE_RANGE) ? ARENA_DOJO : ((arena_opt < ARENA_COUNT) ? arena_opt : ARENA_DOJO);
    start_round();
}

static void begin_ui_screen(void) {
    adv_sp_idx = 0;
    ppu_off();
    set_vram_update(NULL);
    /* Disarm any pending adventure unit (view changes anyway). */
    adv_vram_seq = 0;
    adv_vram_ack = 0;
    adv_pup_dlg = 0;
    oam_clear();
    shake_tmr = 0;
    ot_active = 0;
    pal_bg(bg_pal);
    pal_spr(spr_pal);
    pal_bright(4);
    scroll(0, 0);
}

static void enter_splash(void) {
    begin_ui_screen();
    pal_bg(palette_splash);
    pal_spr(palette_splash);
    pal_bright(0);
    mmc1_set_bank(0);
    bgm_stop_b0();
    draw_splash_screen_b0();
    splash_timer = 0;
    game_state = STATE_SPLASH;
    ppu_on_all();
}

static void enter_title(unsigned char start_bgm) {
    begin_ui_screen();
    mmc1_set_bank(0);
    if (start_bgm) bank0_bgm(BGM_TITLE);
    init_title_demo_b0();
    mmc1_set_bank(12);
    draw_title_screen_b12();
    game_state = STATE_TITLE;
    ppu_on_all();
}

static void enter_menu(unsigned char start_bgm) {
    begin_ui_screen();
    if (game_mode == MODE_ADVENTURE) {
        if (menu_cursor != 5 && menu_cursor != 6 && menu_cursor != 10 && menu_cursor != 11) menu_cursor = 5;
    } else if (game_mode == MODE_TRIALS && menu_cursor >= 1 && menu_cursor <= 4) {
        menu_cursor = 0;
    }
    mmc1_set_bank(0);
    if (start_bgm) bank0_bgm(BGM_TITLE);
    draw_menu_screen_b0();
    update_menu_cursor_b0(menu_cursor);
    game_state = STATE_MENU;
    ppu_on_all();
}

static void poll_all_pads(void) {
    pad_prev[0] = pad_cur[0];
    if (game_mode != MODE_ADVENTURE) {
        if (slot_cfg[2] == SLOT_HUMAN || slot_cfg[3] == SLOT_HUMAN) {
            pad_prev[1] = pad_cur[1];
            pad_prev[2] = pad_cur[2];
            pad_prev[3] = pad_cur[3];
            pad_poll4(pad_cur);
            for (zp_i = 0; zp_i < MAX_PLAYERS; zp_i++) {
                pad_trig[zp_i] = (unsigned char)((pad_cur[zp_i] ^ pad_prev[zp_i]) & pad_cur[zp_i]);
            }
            return;
        }
        if (slot_cfg[1] == SLOT_HUMAN) {
            pad_prev[1] = pad_cur[1];
            pad_cur[1] = pad_poll(1);
            pad_trig[1] = (unsigned char)((pad_cur[1] ^ pad_prev[1]) & pad_cur[1]);
        }
    }
    pad_cur[0] = pad_poll(0);
    pad_trig[0] = (unsigned char)((pad_cur[0] ^ pad_prev[0]) & pad_cur[0]);
}

static unsigned char m_i, m_alive_cnt, m_last_alive, m_t0, m_t1, m_round_done, m_slow_skip;

/* Tall gated scroll lives in BANK5 now (see tall_store_scroll_b5, called
   at the end of bank_adv_work while bank 5 is mapped): fixed main.c only
   calls scroll() for banners/menus. */

void main(void) {

    ppu_off();
    pal_bg(bg_pal);
    pal_spr(spr_pal);
    bank_bg(0);
    bank_spr(1);

    mmc1_set_bank(0);
    sfx_init_b0();

    enter_splash();

#ifdef MESEN_BOOT_TEST
    /* Headless-test boot path (Mesen testrunner exposes no controllers):
       jump straight into tall stage 8 with godmode, exactly as the
       adventure menu would after picking the stage. Only compiled in
       for the build/Bowkai-mesen.nes test ROM (make test-mesen). */
    game_mode = MODE_ADVENTURE;
    adv_stage_opt = 8;
    adv_godmode = 1;
    start_match();
    adv_zone_cur = 1;
    start_round();
#endif

    while (1) {
        ppu_wait_nmi();
        /* Flat Adventure Sprite-0 HUD split now runs inside NMI (neslib.sinc)
           using the double-buffered adv_sp_* ZP pair so overrun frames never
           miss the split and flash the playfield to scroll (0, 0). */
        /* Do NOT clear a still-unapplied adventure unit: the streamer
           already advanced past it, and the NMI must still pick it up.
           Clearing here is what used to strand rows mid-scroll (the NMI
           then had no post-set window before the buffer was rebuilt). */
        if (adv_vram_ack == adv_vram_seq) set_vram_update(NULL);
        frame_cnt++;

        /* Tall PLAY owns its scroll in bank_adv_work (BANK5, end of adv_step):
           store nothing here so a mid-logic NMI (overrun frame) re-applies
           last frame's complete scroll instead of flashing (0,0). Banner
           states still set scroll (0,0) below. */
        if (shake_tmr > 0) shake_tmr--;
        if (game_mode == MODE_ADVENTURE && adv.rows > 26 &&
            (game_state == STATE_PLAY || game_state == STATE_PAUSED)) {
        } else if (shake_tmr > 0 && !(game_mode == MODE_ADVENTURE &&
                   (game_state == STATE_PLAY || game_state == STATE_PAUSED))) {
            scroll((shake_tmr & 2) ? 2 : 0, (shake_tmr & 1) ? 2 : 0);
        } else {
            scroll(0, 0);
        }

        poll_all_pads();
        if (pad_trig[0]) {
            set_rand(((unsigned int)(frame_cnt | 1)) | ((unsigned int)pad_cur[0] << 8));
        }

        if (game_state == STATE_PLAY) {
            if ((pad_cur[0] & PAD_SELECT) && (pad_trig[0] & PAD_START)) {
                if (game_mode == MODE_RANGE) enter_title(1); else enter_menu(1);
                continue;
            }
            if (pad_trig[0] & PAD_START) {
                mmc1_set_bank(0);
                bgm_pause_b0(1);
            enter_pause_dlg:
                game_state = STATE_PAUSED;
                set_vram_update(NULL);
                /* Disarm any pending adventure unit (banner redraws view). */
                adv_vram_seq = 0;
                adv_vram_ack = 0;
                ppu_off();
                mmc1_set_bank(0);
                if (adv_pup_dlg) {
                    draw_pup_dialog_b0(adv_pup_dlg);
                    adv_pup_dlg = 0x80;
                    state_timer = 15;
                } else {
                    draw_pause_banner_b0();
                }
                if (game_mode == MODE_ADVENTURE) {
                    render_sprites();
                    if (adv.rows <= 26) adv_arm_split();
                    else { bank_tall_scroll(); adv_sp_idx = 0x40; }
                }
                ppu_on_all();
                continue;
            }

            if (game_mode == MODE_ADVENTURE) {
                mmc1_set_bank(1);
                adv_step_b1(vram_buf);
                if (adv_pup_dlg && !(adv_pup_dlg & 0x80)) goto enter_pause_dlg;
                if (br_active_cnt || adv_br_pend) {
                    mmc1_set_bank(10);
                    adv_step_brambles_b10();
                }
                if (adv.clear || !p_alive[0]) {
                    trade_tmr++;
                    if (trade_tmr >= ((adv.clear == 1) ? 64 : 40)) {
                        if (adv.clear == 2) {
                            adv_zone_cur = 1;
                            adv_cp_active = 1;
                            adv_cp_stage = adv.stage;
                            adv_cp_zone = 1;
                            adv_cp_x = 0;
                            adv_cp_y = 0;
                            game_state = STATE_ROUND_END;
                            state_timer = 50;
                            bgm_pump_begin();
                            prep_adv_end_banner_b0();
                            draw_banner_b0("AREA 2", "NEXT ZONE...");
                            audio_pump_fixed();
                            ppu_on_all();
                            audio_pump_fixed();
                            bgm_pumping = 0;
                            bank0_sfx(SFX_WIN);
                        } else if (adv.clear) {
                            adv_total_hits += adv.hits_taken;
                            adv_total_sec += adv.time_sec;
                            adv_zone_cur = 0;
                            adv_cp_zone = 0;
                            /* 11-stage campaign (stages 0..10); the index-11 proof ascent is
                               reached via stage select, not sequential progression. */
                            if (adv.stage + 1 < ADV_CAMPAIGN_COUNT) {
                                adv_cp_active = 0;
                                adv_stage_cur = adv.stage + 1;
                                game_state = STATE_ROUND_END;
                                state_timer = 70;
                                prep_adv_end_banner_b0();
                                draw_banner_b0("STAGE CLEAR!", "NEXT STAGE...");
                                ppu_on_all();
                                bank0_sfx(SFX_WIN);
                            } else {
                                char abuf[22];
                                winner_id = 0;
                                game_state = STATE_MATCH_END;
                                prep_adv_end_banner_b0();
                                build_adv_award_b0(abuf, adv_total_hits, (adv_total_sec > 255) ? 255 : (unsigned char)adv_total_sec);
                                draw_award_banner_b0("ADVENTURE CLEAR!", abuf, "START:RETRY  SEL:MENU");
                                ppu_on_all();
                                bank0_bgm(BGM_VICTORY);
                                bank0_sfx(SFX_WIN);
                            }
                        } else {
                            game_state = STATE_ROUND_END;
                            state_timer = 55;
                            prep_adv_end_banner_b0();
                            draw_banner_b0("TRY AGAIN!", "RETRYING STAGE...");
                            ppu_on_all();
                        }
                        continue;
                    }
                }
                if (adv.rows <= 26) adv_arm_split();
                else adv_sp_idx = 0x40;
                render_sprites();
                /* Tall scroll is stored by bank_adv_work (BANK5) at the end
                   of adv_step_b1, from the same camera the OAM and VRAM
                   units were built with -- never here, and never at the top
                   of the loop (a mid-logic NMI must re-apply last frame's
                   complete scroll, not a half-built one or (0,0)). */
                audio_frame();
                continue;
            }

            if (game_mode != MODE_TRIALS && game_mode != MODE_RANGE) {
                bank_bot_update();
            }
            m_alive_cnt = 0;
            m_last_alive = 255;
            m_t0 = 0;
            m_t1 = 0;
            for (m_i = 0; m_i < MAX_PLAYERS; m_i++) {
                if (p_active[m_i] && p_alive[m_i]) {
                    m_alive_cnt++;
                    m_last_alive = m_i;
                    if (m_i & 1) m_t1 = 1; else m_t0 = 1;
                }
            }

            if (game_mode == MODE_RANGE) {
                m_round_done = 0;
            } else if (game_mode == MODE_TRIALS) {
                m_round_done = (trials_rem == 0 || !p_alive[0]) ? 1 : 0;
            } else if (game_mode == MODE_TEAMS) {
                m_round_done = (m_t0 == 0 || m_t1 == 0) ? 1 : 0;
            } else {
                m_round_done = (m_alive_cnt <= 1) ? 1 : 0;
            }

            m_slow_skip = (m_round_done && trade_tmr > 0 && trade_tmr < 24 && (trade_tmr & 1)) ? 1 : 0;

            if (!m_slow_skip) {
                if (game_mode == MODE_RANGE) {
                    /* Endless practice: no timer or overtime */
                } else if (game_mode == MODE_TRIALS) {
                    trials_sub++;
                    if (trials_sub >= 60) {
                        trials_sub = 0;
                        if (trials_sec < 99) trials_sec++;
                        hud_dirty |= 0x40;
                    }
                } else if (ot_active) {
                    if ((frame_cnt & 15) == 0) {
                        pal_col(14, (frame_cnt & 16) ? 0x16 : 0x27);
                    }
                    ot_ammo_tmr++;
                    if (ot_ammo_tmr >= 120) {
                        ot_ammo_tmr = 0;
                        for (m_i = 0; m_i < MAX_PLAYERS; m_i++) {
                            if (p_active[m_i] && p_alive[m_i] && p_ammo[m_i] == 0) {
                                p_ammo[m_i] = 1;
                                hud_dirty |= bit_mask[m_i];
                            }
                        }
                    }
                } else {
                    play_sub++;
                    if (play_sub >= 60) {
                        play_sub = 0;
                        play_sec++;
                        if (play_sec >= (turbo_mode ? 12 : 15)) {
                            ot_active = 1;
                            shake_tmr = 8;
                            bank0_sfx(SFX_OVERTIME);
                            bank0_bgm(BGM_OVERTIME);
                        }
                    }
                }
                update_players();
                update_arrows();
                if (game_mode == MODE_RANGE) {
                    mmc1_set_bank(10);
                    step_range_b10();
                }
                mmc1_set_bank(2);
                u_t = step_world_b2(ot_active);
                if (u_t) bank0_sfx(u_t);
                if (b2_kill_mask) {
                    for (m_i = 0; m_i < MAX_PLAYERS; m_i++) {
                        if (b2_kill_mask & bit_mask[m_i]) kill_player_by(m_i, (signed char)b2_killer[m_i]);
                    }
                }
            } else {
                u_t = 0;
                mmc1_set_bank(2);
                update_particles_b2();
            }
            if (hud_dirty) {
                mmc1_set_bank(0);
                refresh_hud_vram_b0();
            }
            if (mmc1_bank != 2) mmc1_set_bank(2);
            if (!m_round_done) {
                render_sprites_b2();
                audio_frame();
                continue;
            }

            if (m_round_done) {
                if (game_mode == MODE_TRIALS) {
                    if (trials_rem == 0) {
                        char tbuf[18] = "TIME: 00 SEC";
                        tbuf[6] = '0' + (trials_sec / 10);
                        tbuf[7] = '0' + (trials_sec % 10);
                        winner_id = 0;
                        game_state = STATE_MATCH_END;
                        prep_banner_b0();
                        draw_award_banner_b0("TRIALS CLEAR!", tbuf, "START:RETRY  SEL:MENU");
                        ppu_on_all();
                        refresh_hud_vram_b0();
                        bank0_bgm(BGM_VICTORY);
                        bank0_sfx(SFX_WIN);
                    } else {
                        trade_tmr++;
                        if (trade_tmr >= 36) {
                            game_state = STATE_ROUND_END;
                            state_timer = 50;
                            prep_banner_b0();
                            draw_trials_fail_b0();
                            ppu_on_all();
                        }
                    }
                } else {
                    trade_tmr++;
                    if (trade_tmr >= 35) {
                        if (game_mode == MODE_TEAMS) {
                            winner_id = (m_t0 && !m_t1) ? 0 : ((!m_t0 && m_t1) ? 1 : 255);
                            if (winner_id < 2) {
                                p_wins[winner_id]++;
                                if (p_active[winner_id + 2]) p_wins[winner_id + 2]++;
                                hud_dirty = 0x0F;
                            }
                            if (winner_id < 2 && p_wins[winner_id] >= target_wins) {
                                char abuf[22];
                                game_state = STATE_MATCH_END;
                                prep_banner_b0();
                                build_match_award_b0(abuf);
                                draw_award_banner_b0((winner_id == 0) ? "TEAM A CHAMP!" : "TEAM B CHAMP!", abuf, "START:REMATCH SEL:MENU");
                                ppu_on_all();
                                refresh_hud_vram_b0();
                                bank0_bgm(BGM_VICTORY);
                                bank0_sfx(SFX_WIN);
                            } else {
                                game_state = STATE_ROUND_END;
                                state_timer = turbo_mode ? 60 : 85;
                                prep_banner_b0();
                                draw_banner_b0((winner_id == 255) ? "ROUND DRAW!" : ((winner_id == 0) ? "TEAM A WINS!" : "TEAM B WINS!"), "NEXT ROUND...");
                                ppu_on_all();
                                refresh_hud_vram_b0();
                                bank0_sfx(SFX_WIN);
                            }
                        } else {
                            winner_id = (m_alive_cnt == 1) ? m_last_alive : 255;
                            if (winner_id < MAX_PLAYERS) {
                                p_wins[winner_id]++;
                                hud_dirty |= bit_mask[winner_id];
                            }
                            if (winner_id < MAX_PLAYERS && p_wins[winner_id] >= target_wins) {
                                char wbuf[16] = "P1 CHAMPION!";
                                char abuf[22];
                                wbuf[1] = '1' + winner_id;
                                game_state = STATE_MATCH_END;
                                prep_banner_b0();
                                build_match_award_b0(abuf);
                                draw_award_banner_b0(wbuf, abuf, "START:REMATCH SEL:MENU");
                                ppu_on_all();
                                refresh_hud_vram_b0();
                                bank0_bgm(BGM_VICTORY);
                                bank0_sfx(SFX_WIN);
                            } else {
                                char rbuf[16] = "P1 WINS ROUND!";
                                game_state = STATE_ROUND_END;
                                state_timer = turbo_mode ? 60 : 85;
                                prep_banner_b0();
                                if (winner_id == 255) {
                                    draw_banner_b0("ROUND DRAW!", "NEXT ROUND...");
                                } else {
                                    rbuf[1] = '1' + winner_id;
                                    draw_banner_b0(rbuf, "NEXT ROUND...");
                                }
                                ppu_on_all();
                                refresh_hud_vram_b0();
                                bank0_sfx(SFX_WIN);
                            }
                        }
                    }
                }
            }
        } else if (game_state == STATE_SPLASH) {
            splash_timer++;
            if (splash_timer <= 16) {
                pal_bright((unsigned char)(splash_timer >> 2));
                if (splash_timer == 16) bank0_sfx(SFX_BOOT);
            } else if (splash_timer >= (SPLASH_FRAMES - 16)) {
                unsigned char rem = (unsigned char)(SPLASH_FRAMES - splash_timer);
                pal_bright((unsigned char)(rem >> 2));
            } else {
                pal_bright(4);
            }
            if (splash_timer >= SPLASH_FRAMES ||
                (splash_timer > 12 && (pad_trig[0] & (PAD_START | PAD_A)))) {
                enter_title(1);
            }
        } else if (game_state == STATE_TITLE) {
            if (pad_trig[0] & (PAD_START | PAD_A)) {
                bank0_sfx(SFX_ACCEPT);
                if (title_sel == 2) {
                    pal_col(30, 0x27);
                    game_mode = MODE_RANGE;
                    start_match();
                } else {
                    game_mode = title_sel ? mp_mode : MODE_ADVENTURE;
                    menu_cursor = 0;
                    enter_menu(0);
                }
            } else {
                if (pad_trig[0] & (PAD_UP | PAD_DOWN | PAD_SELECT)) {
                    if (pad_trig[0] & PAD_UP) title_sel = (title_sel == 0) ? 2 : (title_sel - 1);
                    else title_sel = (title_sel == 2) ? 0 : (title_sel + 1);
                    bank0_sfx(SFX_MENU);
                    mmc1_set_bank(0);
                    build_title_cur_b0(vram_buf, title_sel);
                    set_vram_update(vram_buf);
                }
                mmc1_set_bank(2);
                step_title_demo_b2();
                render_sprites_b2();
                mmc1_set_bank(6);
                step_title_lightning_b6();
                audio_frame();
                continue;
            }
        } else if (game_state == STATE_MENU) {
            unsigned char act;
            mmc1_set_bank(0);
            act = handle_menu_b0(vram_buf);
            if (act == 1) start_match();
            else if (act == 2) enter_title(0);
        } else if (game_state == STATE_ROUND_IN) {
            state_timer--;
            if (state_timer == 0) {
                clear_banner_reload_arena();
                audio_frame();
                ppu_wait_nmi();
                poll_all_pads();
                game_state = STATE_PLAY;
                if (game_mode == MODE_ADVENTURE && adv.rows > 26) bank_tall_scroll();
                render_sprites();
                audio_frame();
                continue;
            }
        } else if (game_state == STATE_ROUND_END) {
            mmc1_set_bank(2);
            update_particles_b2();
            state_timer--;
            if (state_timer == 0) {
                round_num++;
                if (game_mode != MODE_ADVENTURE && arena_opt == ARENA_COUNT) {
                    arena_idx = (arena_idx + 1) % ARENA_COUNT;
                }
                start_round();
            }
        } else if (game_state == STATE_MATCH_END) {
            mmc1_set_bank(2);
            update_particles_b2();
            if (pad_trig[0] & PAD_START) {
                bank0_sfx(SFX_ACCEPT);
                start_match();
            } else if (pad_trig[0] & PAD_SELECT) {
                bank0_sfx(SFX_MENU);
                enter_menu(1);
            }
        } else if (game_state == STATE_PAUSED) {
            if (adv_pup_dlg) {
                if (state_timer > 0) state_timer--;
                else if (pad_trig[0] & (PAD_A | PAD_B | PAD_START)) {
                    adv_pup_dlg = 0;
                    hud_dirty |= 1;
                    bank0_sfx(SFX_ACCEPT);
                    goto resume_play;
                }
            } else if (pad_trig[0] & PAD_START) {
                mmc1_set_bank(0);
                bgm_pause_b0(0);
            resume_play:
                clear_banner_reload_arena();
                game_state = STATE_PLAY;
                if (game_mode == MODE_ADVENTURE && adv.rows > 26) bank_tall_scroll();
            } else if (pad_trig[0] & PAD_SELECT) {
                if (game_mode == MODE_RANGE) enter_title(1); else enter_menu(1);
            }
        }

        render_sprites();
        audio_frame();
    }
}
