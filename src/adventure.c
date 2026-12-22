#include "game.h"
#include "sfx.h"
#include "adv_common.h"

/* Bank 1: Adventure Mode Runtime — Sidescrolling Parkour, 3-HP Combat, Enemies & End Bosses */

typedef char adv_state_fits[0x115 - sizeof(AdvState)];
/* Guard exact AdvState byte size (276B) matching offsets in tools/verify_rom.lua */
typedef char adv_state_sz_lo[1 + sizeof(AdvState) - 276];
typedef char adv_state_sz_hi[1 + 276 - sizeof(AdvState)];

/* Arrow/particle world coords (ADV_BSS; moved out of AdvState for WRAM room) */
unsigned int adv_ax[MAX_ARROWS];
unsigned int adv_ay[MAX_ARROWS];
unsigned int adv_pwx[MAX_PARTICLES];
unsigned int adv_pwy[MAX_PARTICLES];
unsigned char adv_arr_type[ADV_ARROW_SLOTS];
unsigned char adv_arr_cnt[ADV_ARROW_SLOTS];
unsigned char adv_arr_sel;
unsigned int  adv_seen_pups;
unsigned char adv_pup_dlg;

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
/* Boss AI handlers: each also covers its warlord variant (BOSS_* aliases in game.h). */

unsigned char adv_c_cols, adv_c_lock, adv_c_bcol, adv_c_rows;

/* adv_col_at, adv_clip_sx/sy and the particle body are shared with BANK5
   through src/adv_common.h. BANK1 owns the flat ASM collision fast path
   (crt0.s BANK1 segment), so the header calls it directly here; tall stages
   go through the fixed-bank bank_adv_col wrapper. */

extern unsigned char __fastcall__ fast_adv_plr_post_b1(void);
extern unsigned char __fastcall__ fast_adv_portal_chk_b1(void);
extern unsigned char __fastcall__ fast_adv_flush_crack_q_b1(unsigned char vpos);
extern unsigned char __fastcall__ fast_adv_gnd_still_b1(void);

/* One shared body, called ~15x per frame: keep it a function in this bank. */
static void adv_spawn_particle(unsigned int wx, unsigned int wy, unsigned char tile, unsigned char pal) {
    ADV_SPAWN_PARTICLE(wx, wy, tile, pal);
}

/* Snap camera to safe respawn ledge when within <= 1 tile per axis of current camera. */
static void adv_snap_safe_cam(void) {
    unsigned int nx = (adv.safe_x > 104) ? (adv.safe_x - 104) : 0;
    unsigned int max_cx = (unsigned int)adv.cols * 8 - 256;
    unsigned int ny = (adv.safe_y > 120) ? (adv.safe_y - 120) : 0;
    if (nx > max_cx) nx = max_cx;
    if (adv.rows > 26) {
        signed int mx = ((signed int)adv.rows * 8 - 216) & ~7;
        if ((signed int)ny > mx) ny = (unsigned int)mx;
        if ((signed int)ny < ARENA_Y_TOP) ny = ARENA_Y_TOP;
    } else {
        ny = 0;
    }
    ny &= ~7;
    if ((nx >= adv.cam_x ? nx - adv.cam_x : adv.cam_x - nx) <= 8) adv.cam_x = nx;
    if ((ny >= adv.cam_y ? ny - adv.cam_y : adv.cam_y - ny) <= 8) adv.cam_y = ny;
}

/* Exported for BANK5 actors: player damage mutates the camera/checkpoint
   state owned by this bank, so they call back in rather than duplicate it. */
void adv_hurt_player_b1(unsigned char is_pit);
void adv_hurt_player_b1(unsigned char is_pit) {
    if (!p_alive[0] || adv.clear) return;
    if (adv_godmode) {
        /* GODMODE YES: player can't die. Pits still rescue to the safe
           ledge (otherwise the fall would never resolve); hits just grant
           brief invulnerability with no HP loss. */
        if (is_pit) {
            adv.px = adv.safe_x;
            adv.py = adv.safe_y;
            adv_snap_safe_cam();
            p_px[0] = adv_clip_sx(adv.px, adv.cam_x);
            p_py[0] = adv_clip_sy(adv.py, adv.cam_y);
            p_vx[0] = 0;
            p_vy[0] = 0;
            p_ground[0] = 1;
            p_invuln[0] = 30;
        } else {
            if (p_invuln[0] == 0) p_invuln[0] = 30;
        }
        return;
    }
    if (is_pit != 1 && p_invuln[0] > 0) return;

    if (is_pit != 1 && p_shield[0]) {
        p_shield[0] = 0;
        p_invuln[0] = 45;
        p_vy[0] = -36;
        shake_tmr = 6;
        adv_spawn_particle(adv.px + 2, adv.py + 2, SPR_CATCH2, 1);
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
        adv_spawn_particle(adv.px + 2, adv.py + 2, SPR_PUFF_L, 0);
        if (is_pit) {
            adv.px = adv.safe_x;
            adv.py = adv.safe_y;
            /* Snap the camera to the safe ledge only when the jump fits what
               the per-frame streamer can reheal (<= 1 tile per axis; the
               flat column and tall row/col streamers emit one edge per
               frame). Bigger jumps are left to the smooth follow: an
               instant multi-tile snap would leave stale columns/rows on
               screen, as the streamer only fires while the camera moves. */
            adv_snap_safe_cam();
            p_px[0] = adv_clip_sx(adv.px, adv.cam_x);
            p_py[0] = adv_clip_sy(adv.py, adv.cam_y);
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
        {
            unsigned char sx = adv_clip_sx(adv.px, adv.cam_x);
            unsigned char sy = adv_clip_sy(adv.py, adv.cam_y);
            puff_x[0] = (sx > 234) ? 240 : (unsigned char)(sx + 6);
            puff_y[0] = (sy > 204) ? 204 : (unsigned char)(sy + 5);
            puff_pal[0] = 0;
            puff_tmr[0] = PUFF_FRAMES;
        }
        play_sfx_b1(SFX_DEATH);
    }
}

unsigned char adv_fire_arrow_b1(unsigned char owner, unsigned int wx, unsigned int wy, unsigned char dir, unsigned char kind);
unsigned char adv_fire_arrow_b1(unsigned char owner, unsigned int wx, unsigned int wy, unsigned char dir, unsigned char kind) {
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
    adv_ax[best] = wx;
    adv_ay[best] = wy;
    a_px[best] = adv_clip_sx(wx, adv.cam_x);
    a_py[best] = adv_clip_sy(wy, adv.cam_y);
    a_subx[best] = 0;
    a_suby[best] = 0;
    if (owner == 5) {
        /* Running Ninja shuriken: steady horizontal flight faster than the ninja, jumpable */
        a_vx[best] = (dir == DIR_W) ? -48 : 48;
        a_vy[best] = 0;
    } else if (kind == ARR_BOLT || kind == ARR_LASER) {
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

/* Tall sprite HUD (_adv_draw_hud_b1) lives in BANK14; flat HUD text emitter lives in BANK9. */

static unsigned char adv_append_hud(unsigned char *vbuf, unsigned char pos) {
    (void)vbuf;
    zp_tmp = pos;
    bank_call_b9(4);
    return zp_tmp;
}

static unsigned int adv_row_off_b1(unsigned char r);

static void adv_step_player(void) {
    unsigned char pad = pad_cur[0], trig = pad_trig[0];
    unsigned char gnd = p_ground[0], wall = 0, draw = p_draw[0], dash = p_dash[0], duck;
    unsigned char subx = p_subx[0], suby = p_suby[0];
    signed char vx = p_vx[0], vy = p_vy[0];
    signed char accel = adv_on_ice ? 1 : (turbo_mode ? 7 : MOVE_ACCEL);
    signed char decel = adv_on_ice ? 1 : MOVE_DECEL;
    signed char maxvx = turbo_mode ? 32 : MAX_RUN_VX;
    signed char nmaxvx = turbo_mode ? -32 : -MAX_RUN_VX;
    unsigned char dash_len = turbo_mode ? 18 : 28;
    unsigned char t, c1, c2;
    unsigned int yt, yb, py = adv.py, prev_b;
    unsigned int min_x, max_x;
    unsigned int xl, xr;

    if (!p_alive[0] || adv.clear == 2) return;

    if (adv_custom_chr == 7) {
        if (gnd && py + PLR_H >= ARENA_Y_TOP) {
            c1 = (unsigned char)((py + PLR_H - ARENA_Y_TOP) >> 3);
            c2 = (unsigned char)((adv.px + 6) >> 3);
            t = (c1 < adv.rows && c2 < adv.cols) ? arena_map[adv_row_off_b1(c1) + c2] : 0;
            if (t) adv_on_ice = (unsigned char)(t == TILE_ICE || (t >= 0xB4 && t < 0xC0));
        } else {
            adv_on_ice = 0;
        }
        accel = adv_on_ice ? 1 : (turbo_mode ? 7 : MOVE_ACCEL);
        decel = adv_on_ice ? 1 : MOVE_DECEL;
    }

    zp_i = 0;
    fast_dec_timers();

    if (pad & PAD_LEFT) p_facing[0] = 1;
    else if (pad & PAD_RIGHT) p_facing[0] = 0;
    t = adv_dpad_aim[pad >> 4];
    p_aim[0] = (t == 255) ? (p_facing[0] ? DIR_W : DIR_E) : t;

    if ((trig & PAD_SELECT) && !(pad & PAD_START)) {
        bank_call_b9(2);
    }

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
        if (gnd && (pad & 0xF0)) p_aim_lock[0] = 1;
        if (p_ammo[0] > 0) {
            unsigned char kind = (p_spec_cnt[0] > 0) ? p_arrtype[0] : ARR_NORMAL;
            if (adv_fire_arrow_b1(0, adv.px + (PLR_W >> 1), py + (PLR_H >> 1) - 1, p_aim[0], kind)) {
                p_ammo[0]--;
                if (kind != ARR_NORMAL) {
                    if (adv_arr_sel >= 1 && adv_arr_sel <= ADV_ARROW_SLOTS && adv_arr_cnt[adv_arr_sel - 1] > 1) {
                        p_spec_cnt[0] = --adv_arr_cnt[adv_arr_sel - 1];
                    } else {
                        bank_call_b9(3);
                    }
                }
                hud_dirty |= 0x80; /* Defer HUD flush 1 frame to decouple from fire+SFX peak */
                play_sfx_b1(SFX_SHOOT);
            }
        }
    }
    if (p_aim_lock[0]) {
        if (!(pad & 0xF0)) p_aim_lock[0] = 0;
        else if (gnd && !draw) pad &= 0x0F;
    }

    if (trig & (PAD_LEFT | PAD_RIGHT)) {
        t = (trig & PAD_LEFT) ? 1 : 2;
        if (p_tap_dir[0] == t && p_tap_tmr[0] > 0 && p_dash_cd[0] == 0) {
            draw = 0;
            p_aim_lock[0] = 0;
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
    } else if (!(adv_spr_lock & 0x7F)) {
        unsigned char no_mv = (unsigned char)((draw && gnd) || duck);
        if (!no_mv && (pad & PAD_LEFT)) {
            if (vx > nmaxvx) {
                vx -= accel;
                if (vx < nmaxvx) vx = nmaxvx;
            } else if (vx < nmaxvx && (frame_cnt & 1)) {
                vx++;
            }
        } else if (!no_mv && (pad & PAD_RIGHT)) {
            if (vx < maxvx) {
                vx += accel;
                if (vx > maxvx) vx = maxvx;
            } else if (vx > maxvx && (frame_cnt & 1)) {
                vx--;
            }
        } else {
            if (vx > decel) vx -= decel;
            else if (vx < -decel) vx += decel;
            else vx = 0;
        }
    }

    /* 16-bit X movement + solid wall collision */
    if (vx != 0) {
        signed int sx = (signed int)subx + vx;
        signed int dx = sx >> 4;
        min_x = adv.boss_lock ? (adv.boss_cam_x + 8) : 8;
        max_x = ((unsigned int)adv.cols << 3) - 20;
        subx = (unsigned char)(sx & 0x0F);
        if ((signed int)adv.px + dx < (signed int)min_x) {
            adv.px = min_x;
            vx = 0;
        } else {
            adv.px = (unsigned int)((signed int)adv.px + dx);
            if (adv.px > max_x) { adv.px = max_x; vx = 0; }
        }
        yt = py + 2;
        yb = py + (PLR_H - 2);
        if (vx > 0) {
            xr = adv.px + (PLR_W - 1);
            if (adv_col_at(xr, yt) >= COL_SOLID || adv_col_at(xr, yb) >= COL_SOLID) {
                adv.px = (xr & 0xFFF8U) - PLR_W;
                subx = 15;
                vx = 0;
                if (!gnd) wall = 2;
            }
        } else if (vx < 0) {
            xl = adv.px;
            if (adv_col_at(xl, yt) >= COL_SOLID || adv_col_at(xl, yb) >= COL_SOLID) {
                adv.px = (xl & 0xFFF8U) + 8;
                subx = 0;
                vx = 0;
                if (!gnd) wall = 1;
            }
        }
    }
    if (!gnd && wall == 0 && (pad & (PAD_LEFT | PAD_RIGHT))) {
        yt = py + 2;
        yb = py + (PLR_H - 2);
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

    if (gnd && dash == 0 && p_dash_cd[0] > 6) p_dash_cd[0] = 6;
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
        } else {
            unsigned char wdir = wall;
            if (wdir == 0 && !gnd) {
                yt = py + 2;
                yb = py + (PLR_H - 2);
                if (adv_col_at(adv.px - 3, yt) >= COL_SOLID || adv_col_at(adv.px - 3, yb) >= COL_SOLID) wdir = 1;
                else if (adv_col_at(adv.px + PLR_W + 2, yt) >= COL_SOLID || adv_col_at(adv.px + PLR_W + 2, yb) >= COL_SOLID) wdir = 2;
            }
            if (wdir != 0) {
                /* Celeste Wall-Bounce if jumping out of dash, + instant dash refresh! */
                vy = (dash > 0) ? -66 : WALL_JUMP_VY;
                dash = 0; p_dash[0] = 0;
                p_dash_cd[0] = 0;
                if ((wdir == 1 && ((pad & PAD_LEFT) || ((pad & PAD_UP) && !(pad & PAD_RIGHT)))) ||
                    (wdir == 2 && ((pad & PAD_RIGHT) || ((pad & PAD_UP) && !(pad & PAD_LEFT))))) {
                    vx = (wdir == 1) ? 10 : -10;
                } else {
                    vx = (wdir == 1) ? WALL_JUMP_VX : -WALL_JUMP_VX;
                    p_facing[0] = (wdir == 1) ? 0 : 1;
                }
                p_jbuf[0] = 0;
                adv_spawn_particle(adv.px + 2, py + 6, SPR_PUFF_S, 0);
            } else if (p_wings[0] && p_airjump[0]) {
                p_airjump[0] = 0;
                vy = JUMP_VY;
                p_jbuf[0] = 0;
                adv_spawn_particle(adv.px + 2, py + 10, SPR_CATCH1, 0);
            }
        }
        if (!p_jbuf[0]) play_sfx_b1(SFX_JUMP);
    }

    /* Fast grounded vertical path: avoids ~1000 cycles of C 16-bit Y physics on every standing/running frame */
    if (gnd && vy == 0 && suby == 0 && p_drop[0] == 0 && dash == 0 && fast_adv_gnd_still_b1()) {
        goto adv_plr_y_done;
    }

    if (!adv_spr_lock && vy < -22 && !(pad & PAD_A)) vy = -22;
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
        if (ny > (signed int)adv.rows * 8 + 16) ny = (signed int)adv.rows * 8 + 16;
        py = (unsigned int)ny;
    }
    gnd = 0;
    xl = adv.px + 1;
    xr = adv.px + (PLR_W - 2);
    /* Snap masks clear the low 3 bits only: masking with 0xF8 would drop
       world-Y bits above 255 and teleport the player in tall (52-row) maps. */
    if (vy < 0) {
        if (adv_col_at(xl, py) >= COL_SOLID || adv_col_at(xr, py) >= COL_SOLID) {
            py = ((py - ARENA_Y_TOP) & 0xFFF8U) + ARENA_Y_TOP + 8;
            suby = 0;
            vy = 0;
        }
    } else {
        yb = py + PLR_H;
        c1 = adv_col_at(xl, yb);
        c2 = adv_col_at(xr, yb);
        t = (c1 >= COL_SOLID || c2 >= COL_SOLID);
        if (!t && (c1 == COL_ONEWAY || c2 == COL_ONEWAY) &&
            (p_drop[0] == 0 || (adv.boss_lock && yb >= adv.boss_floor_y))) {
            unsigned int ptop = (((yb - ARENA_Y_TOP) & 0xFFF8U) + ARENA_Y_TOP + 2);
            if (prev_b <= ptop) t = 1;
        }
        if (t) {
            py = ((yb - ARENA_Y_TOP) & 0xFFF8U) + ARENA_Y_TOP - PLR_H;
            suby = 0;
            vy = 0;
            gnd = 1;
        }
        /* Gashadokuro Kraid-style stuck femur platforms on left wall (en_type == 2) */
        if (!gnd && p_drop[0] == 0 && adv.boss_lock && adv.boss_type == BOSS_GASHADOKURO &&
            xr >= adv.boss_cam_x + 8 && xl <= adv.boss_cam_x + 52) {
            for (zp_i = 0; zp_i < 3; zp_i++) {
                if (adv.en_type[zp_i] == 2) {
                    unsigned int fy = (adv.en_y[zp_i] >> 4) + 3;
                    if (prev_b <= fy + 4 && yb >= fy) {
                        py = fy - PLR_H;
                        suby = 0;
                        vy = 0;
                        gnd = 1;
                        break;
                    }
                }
            }
        }
    }

adv_plr_y_done:
    p_subx[0] = subx;
    p_suby[0] = suby;
    p_vx[0] = vx;
    p_vy[0] = vy;
    adv.py = py;
    p_ground[0] = gnd;
    p_wall[0] = wall;
    p_draw[0] = draw;
    p_anim[0]++;

    /* Save safe ledge checkpoint & pit check only outside locked boss chamber */
    {
        unsigned int world_h = (unsigned int)adv.rows << 3;
        if (!adv.boss_lock && py >= world_h + 8 &&
            adv_col_at(adv.px + 6, world_h + 20) == COL_EMPTY) {
            adv_hurt_player_b1(1);
            return;
        }
        if (fast_adv_plr_post_b1()) {
            adv_hurt_player_b1((adv.stage >= 3 && !adv.boss_lock) ? 2 : 0);
            return;
        }
    }
}

static void adv_area_hit(unsigned int bx, unsigned int by, unsigned char is_bomb) {
    unsigned char k;
    unsigned int bx24 = bx + 24;
    for (k = 0; k < MAX_ADV_ENEMIES; k++) {
        zp_tmp = adv.en_type[k];
        if (zp_tmp == EN_NONE) continue;
        if ((unsigned int)(bx24 - adv.en_x[k]) <= 52 && ABS_DIFF16_LT(by, adv.en_y[k] + 8, 28)) {
            if (adv.en_hp[k] > 1) {
                adv.en_hp[k]--;
                if (zp_tmp == EN_ONI) adv.en_tmr[k] = 16;
                adv_spawn_particle(bx, by, SPR_SPARK, 3);
            } else {
                adv.en_type[k] = EN_NONE;
                adv_spawn_particle(adv.en_x[k], adv.en_y[k], is_bomb ? SPR_PUFF_L : SPR_SPARK, is_bomb ? 2 : 3);
            }
        }
    }
    if (!adv.boss_lock && (unsigned int)(bx - adv.cam_x) < 252 && (unsigned int)(by - adv.cam_y) < 228) {
        SPAWN_VFX((unsigned char)(bx - adv.cam_x), (unsigned char)(by - adv.cam_y),
                  is_bomb ? VFX_BOMB : VFX_BOLT, is_bomb ? 20 : 15);
    } else if (is_bomb) {
        adv_spawn_particle(bx, by, SPR_BLAST, 0);
    }
    if (is_bomb) play_sfx_b1(SFX_BOMB);
}

static unsigned int adv_row_off_b1(unsigned char r) {
    if (adv.rows <= 26) return (unsigned int)r << 8;
    if (adv.cols > 96)  return (unsigned int)r << 7;
    if (adv.cols > 64)  return ((unsigned int)r << 6) + ((unsigned int)r << 5);
    return (unsigned int)r << 6;
}

static unsigned char adv_emit_tile_clear(unsigned char *vbuf, unsigned char vpos, unsigned char cc, unsigned char cr) {
    unsigned char r;
    (void)vbuf;
    if (adv.rows > 26) {
        /* Tall maps: world row cr lives at NT row (cr+3)%30. */
        r = (unsigned char)((cr + ARENA_ROW_OFF) % 30);
    } else {
        r = (unsigned char)(cr + ARENA_ROW_OFF);
    }
    vram_buf[vpos++] = (unsigned char)(((cc & 32) ? 0x24 : 0x20) | (r >> 3));
    vram_buf[vpos++] = (unsigned char)(((r & 7) << 5) | (cc & 31));
    vram_buf[vpos++] = arena_map[adv_row_off_b1(cr) + cc];
    return vpos;
}

static unsigned char adv_step_arrows(unsigned char *vbuf, unsigned char vpos, unsigned char can_emit) {
    unsigned char i, k, dir, kind, c1;
    unsigned char any_stuck_onscreen = 0;
    unsigned int old_x, ax, cam0 = adv.cam_x, cam1 = adv.cam_y, px0 = adv.px;
    unsigned int old_y, ay, py0 = adv.py;

    /* Flush any deferred cracked-tile nametable clears from earlier high-traffic frames.
       When the previous vram unit is still unapplied (!can_emit), leave the
       queue alone: popping here would overwrite the pending unit. */
    if (can_emit && adv.crack_q_cnt > 0) {
        if (adv.rows <= 26) {
            vpos = fast_adv_flush_crack_q_b1(vpos);
        } else {
            while (adv.crack_q_cnt > 0 && vpos <= 9) {
                unsigned char qi = --adv.crack_q_cnt;
                unsigned char qc = adv.crack_q_c[qi];
                if ((unsigned int)((((unsigned int)qc << 3) + 7) - cam0) < 279) {
                    vpos = adv_emit_tile_clear(vbuf, vpos, qc, adv.crack_q_r[qi]);
                }
            }
        }
    }

    for (i = 0; i < MAX_ARROWS; i++) {
        if (a_state[i] == ARROW_FREE) continue;

        if (a_state[i] == ARROW_STUCK) {
            ax = adv_ax[i];
            ay = adv_ay[i];
            if (a_age[i] != 255) a_age[i]++;
            /* TowerFall Bomb Arrow: stick to wall & tick down 16 frames then explode! */
            if (a_kind[i] == ARR_BOMB) {
                a_px[i] = adv_clip_sx(ax, cam0);
                a_py[i] = adv_clip_sy(ay, cam1);
                if (a_age[i] >= 16) {
                    a_state[i] = ARROW_FREE;
                    a_kind[i] = ARR_NORMAL;
                    adv_area_hit(ax, ay, 1);
                    if (adv_custom_chr) {
                        adv_brk_bx = ax;
                        adv_brk_by = ay;
                        bank_call_b11(5);
                    }
                }
                continue;
            }
            any_stuck_onscreen = 1;
            if (((i ^ frame_cnt) & 1) == 0) {
                if ((unsigned int)(ax + 8 - cam0) >= 272 || ay < cam1 || ay >= cam1 + 240 || a_age[i] >= 240) {
                    a_state[i] = ARROW_FREE;
                    if (p_ammo[0] < MAX_AMMO) {
                        p_ammo[0]++;
                        hud_dirty |= 1;
                    }
                    continue;
                }
                if (p_alive[0] && p_ammo[0] < MAX_AMMO &&
                    (unsigned int)(ax + 10 - px0) <= 30 &&
                    ABS_DIFF16_LT(ay, py0 + 7, 12)) {
                    p_ammo[0]++;
                    a_state[i] = ARROW_FREE;
                    hud_dirty |= 1;
                    adv_spawn_particle(ax, ay - 3, SPR_SPARK, 0);
                    play_sfx_b1(SFX_PICKUP);
                }
            }
            continue;
        }

        /* ARROW_FLYING */
        kind = a_kind[i];
        if (kind == ARR_LASER) {
            old_x = adv_ax[i];
            old_y = adv_ay[i];
        }
        if (!fast_adv_arrow_step(i)) continue;
        c1 = zp_sa;  /* precomputed adv_col_at(ax, ay) from fast_adv_arrow_step! */
        dir = zp_st; /* raw arena_map tile byte for zero-cost switch detection */

        /* Ultra-fast path for open-air & boring player arrows outside boss lock (~70% fewer C cycles!) */
        if (a_owner[i] == 0 && !adv.boss_lock &&
            (p_catch[0] == 0 || a_grace[i] != 0 || (kind == ARR_DRILL && a_bounce[i] == 2) ||
             (unsigned int)(adv_ax[i] - px0) > PLR_W)) {
            if (kind == ARR_DRILL && a_bounce[i] == 2 && c1 >= COL_SOLID &&
                dir != TILE_DRILL_SW && dir != TILE_TARGET) {
                continue;
            }
            k = fast_adv_arrow_en_hit(i);
            if (k == 255) {
                if (c1 < COL_ONEWAY && kind != ARR_LASER && !(kind == ARR_DRILL && a_bounce[i] == 2)) continue;
            } else {
                ax = adv_ax[i];
                ay = adv_ay[i];
                goto adv_arr_en_hit;
            }
        }

        ax = adv_ax[i];
        ay = adv_ay[i];

        /* Player hit or Parry/Catch (skip immediately for normal flying player arrows when not catching!) */
        if ((a_owner[i] != 0 || (p_catch[0] > 0 && a_grace[i] == 0)) &&
            p_alive[0] &&
            !(p_dash[0] >= 3 && p_catch[0] == 0) &&
            (unsigned int)(ax - px0) <= PLR_W &&
            ay >= py0 && ay <= py0 + PLR_H) {
            if (p_catch[0] > 0 && p_ammo[0] < MAX_AMMO) {
                p_ammo[0]++;
                p_dash_cd[0] = 0;
                if (p_arrtype[0] == ARR_NORMAL) {
                    zp_st = (kind == ARR_BOMB) ? ARR_BOMB : ARR_BOLT;
                    zp_sa = MAX_AMMO;
                    zp_sx = 1;
                    bank_call_b9(1);
                }
                a_state[i] = ARROW_FREE;
                hud_dirty |= 1;
                adv_spawn_particle(ax, ay - 4, SPR_CATCH2, 0);
                play_sfx_b1(SFX_CATCH);
                continue;
            }
            if (a_owner[i] != 0) {
                a_state[i] = ARROW_FREE;
                adv_hurt_player_b1(0);
                continue;
            }
        }

        /* Player arrows hit Enemies (when catching) or End Boss (in locked boss chambers) */
        if (a_owner[i] == 0) {
            unsigned char hit_en = 0;
            if (!adv.boss_lock && p_catch[0] != 0 && a_grace[i] == 0 &&
                !(kind == ARR_DRILL && a_bounce[i] == 2) &&
                (unsigned int)(ax - px0) <= PLR_W) {
                k = fast_adv_arrow_en_hit(i);
                if (k != 255) {
                adv_arr_en_hit:
                    /* Shield Skeleton (EN_SKEL): blocks frontal non-Bomb/non-Drill arrows
                       while shield is raised (en_tmr >= 36); vulnerable from behind or
                       during his spear-thrust opening (en_tmr < 36)! */
                    if (adv.en_type[k] == EN_SKEL && adv.en_tmr[k] >= 36 &&
                        kind != ARR_BOMB && kind != ARR_DRILL &&
                        ((adv.en_vx[k] > 0 && a_vx[i] < 0) || (adv.en_vx[k] <= 0 && a_vx[i] > 0))) {
                        adv_spawn_particle(ax, ay, SPR_SPARK, 3);
                        play_sfx_b1(SFX_CLANG);
                        a_state[i] = ARROW_FREE;
                        if (adv.en_tmr[k] > 52) adv.en_tmr[k] = 52;
                        continue;
                    }
                    zp_tmp = adv.en_type[k];
                    if (adv.en_hp[k] > 1) {
                        adv.en_hp[k]--;
                        if (zp_tmp == EN_ONI) {
                            adv.en_tmr[k] = 16;
                            adv_spawn_particle(ax, ay, SPR_SPARK, 3);
                        }
                    } else {
                        if (zp_tmp == EN_ONI) shake_tmr = 6;
                        adv.en_type[k] = EN_NONE;
                        adv_spawn_particle(ax, ay, SPR_PUFF_L, 1);
                    }
                    play_sfx_b1(SFX_BREAK);
                    if (kind == ARR_BOMB) {
                        a_state[i] = ARROW_FREE;
                        adv_area_hit(ax, ay, 1);
                    } else {
                        if (kind == ARR_BOLT) adv_area_hit(ax, ay, 0);
                        else if (kind == ARR_LASER && !adv.boss_lock && a_px[i] < 248 && a_py[i] < 232) {
                            SPAWN_VFX(a_px[i], a_py[i], VFX_PRISM_SHAT, 12);
                        }
                        if (kind == ARR_BRAMBLE) {
                            a_state[i] = ARROW_STUCK;
                            a_age[i] = 254;
                            adv_br_pend = 1;
                        } else {
                            a_state[i] = ARROW_FREE;
                        }
                        if (p_ammo[0] < MAX_AMMO) {
                            p_ammo[0]++;
                            hud_dirty |= 1;
                        }
                    }
                    continue;
                }
            }

            /* Player arrows hit End Boss (Gashadokuro head-only, Orochi active head, or 48x48 boss) */
            if (adv.boss_lock && adv.boss_active && adv.boss_hp > 0) {
                if (adv.boss_type == BOSS_GASHADOKURO) {
                    if (ax >= adv.boss_cam_x + 170 && ax <= adv.boss_cam_x + 218 && ay >= 32 && ay <= 112) {
                        if (adv.boss_inv == 0) hit_en = 1;
                    } else if (ay > 112 && ay < 200 &&
                               ax >= adv.boss_cam_x + ((ay <= 136) ? 176 : 152)) {
                        a_vx[i] = -24; a_vy[i] = -36; a_dir[i] = DIR_NW; a_age[i] = 20;
                        adv_ax[i] = ax - 4;
                        a_px[i] = adv_clip_sx(adv_ax[i], cam0);
                        adv_spawn_particle(ax - 2, ay - 4, SPR_SPARK, 0);
                        play_sfx_b1(SFX_CLANG);
                        continue;
                    }
                } else if (adv.boss_type == BOSS_OROCHI_FULL) {
                    if (adv.boss_inv == 0 &&
                        (unsigned int)(ax + 3 - adv.boss_x) <= 31 &&
                        ay >= adv.boss_y + 2 && ay <= adv.boss_y + 30) {
                        hit_en = 1;
                    } else if (ay <= 116 && ax >= adv.boss_cam_x + 28 && ax <= adv.boss_cam_x + 228) {
                        a_state[i] = ARROW_STUCK;
                        adv_ay[i] = adv.boss_floor_y - 4;
                        a_py[i] = adv_clip_sy(adv_ay[i], cam1);
                        a_vx[i] = 0; a_vy[i] = 0; a_age[i] = 0;
                        continue;
                    }
                } else if ((unsigned int)(ax + 3 - adv.boss_x) <= 49 &&
                           ay >= adv.boss_y + 2 && ay <= adv.boss_y + 46) {
                    /* Invulnerable states: Nure-onna hidden, Kamaitachi tornado core, Otakemaru dark vortex */
                    if ((adv.boss_type == BOSS_NUREONNA && adv.boss_phase == 0) ||
                        (adv.boss_type == BOSS_KAMAITACHI && adv.boss_phase == 2 && adv.boss_tmr <= 32) ||
                        (adv.boss_type == BOSS_OTAKEMARU && adv.boss_phase == 2)) {
                        /* pass through or ignore while invulnerable */
                    } else if (adv.boss_type == BOSS_USHIONI && adv.boss_phase < 2 &&
                               ((adv.boss_dir && a_vx[i] > 0) || (!adv.boss_dir && a_vx[i] < 0))) {
                        /* Ushi-oni Armored Frontal Horns deflect frontal arrows! Hit from behind or during rear-up! */
                        a_vx[i] = (signed char)(-(a_vx[i] >> 1));
                        a_vy[i] = -36;
                        a_age[i] = 20;
                        orochi_tx = (unsigned char)((ax > cam0 + 8) ? (ax - cam0 - 8) : 0);
                        orochi_ty = (unsigned char)((ay > cam1 + 8) ? (ay - cam1 - 8) : 0);
                        orochi_ox = 12;
                        adv_spawn_particle(ax - 2, ay - 4, SPR_SPARK, 3);
                        play_sfx_b1(SFX_CLANG);
                        continue;
                    } else if (adv.boss_inv == 0) {
                        hit_en = 1;
                    }
                }
                if (hit_en) {
                    unsigned char dmg = (kind == ARR_BOMB) ? 2 : 1;
                    if (adv.boss_hp > dmg) adv.boss_hp -= dmg;
                    else adv.boss_hp = 0;
                    adv.boss_inv = 20;
                    hud_dirty |= 2;
                    shake_tmr = 6;
                    adv_spawn_particle(ax - 4, ay - 4, (kind == ARR_BOMB) ? SPR_BLAST : SPR_SPARK, 3);
                    play_sfx_b1((kind == ARR_BOMB) ? SFX_BOMB : SFX_BREAK);
                    a_state[i] = ARROW_STUCK;
                    if (adv.boss_type == BOSS_GASHADOKURO) {
                        adv_ax[i] = adv.boss_cam_x + 116;
                        a_px[i] = adv_clip_sx(adv_ax[i], cam0);
                    }
                    adv_ay[i] = adv.boss_floor_y - 4;
                    a_py[i] = adv_clip_sy(adv_ay[i], cam1);
                    a_vx[i] = 0; a_vy[i] = 0; a_age[i] = 0; a_kind[i] = ARR_NORMAL;
                    if (adv.boss_hp == 0) {
                        adv.boss_active = 0;
                        adv.clear = 1;
                        if (adv.boss_type >= BOSS_YUKIONNA) {
                            for (k = 0; k < MAX_ADV_ENEMIES; k++) adv.en_type[k] = EN_NONE;
                        }
                        puff_pal[1] = 0; puff_pal[2] = 0;
                        if (adv.boss_type == BOSS_GASHADOKURO) {
                            puff_x[1] = 194; puff_y[1] = 72;  puff_tmr[1] = PUFF_BOSS_FRAMES;
                            puff_x[2] = 194; puff_y[2] = 136; puff_tmr[2] = PUFF_BOSS_FRAMES;
                        } else if (adv.boss_type == BOSS_OROCHI_FULL) {
                            puff_x[1] = orochi_cx; puff_y[1] = orochi_cy; puff_tmr[1] = PUFF_BOSS_FRAMES;
                            puff_x[2] = 128;       puff_y[2] = 76;        puff_tmr[2] = PUFF_BOSS_FRAMES;
                        } else {
                            puff_x[1] = (unsigned char)(adv.boss_x - cam0 + 24);
                            puff_y[1] = (unsigned char)(adv.boss_y - cam1 + 24);
                            puff_tmr[1] = PUFF_BOSS_FRAMES;
                        }
                        play_sfx_b1(SFX_WIN);
                    }
                    continue;
                }
            }
        }

        /* Prism Arrow (ARR_LASER) 90-degree mirror bounce off 45-degree custom slope tiles */
        if (a_owner[i] == 0 && kind == ARR_LASER && a_bounce[i] > 0 && adv_custom_chr) {
            zp_i = i;
            zp_sx = (unsigned char)(old_x >> 3);
            zp_sy = (old_y >= ARENA_Y_TOP) ? (unsigned char)((old_y - ARENA_Y_TOP) >> 3) : 255;
            zp_tmp = 0;
            bank_call_b9(6);
            if (zp_tmp) {
                if (!adv.boss_lock && a_px[i] < 248 && a_py[i] < 232) {
                    SPAWN_VFX(a_px[i], a_py[i], VFX_PRISM_BOUNCE, 10);
                }
                play_sfx_b1(SFX_CLANG);
                continue;
            }
        }

        /* Arrow vs Terrain (c1 already precomputed in fast_adv_arrow_step!) */
        if (c1 >= COL_ONEWAY) {
            if (a_owner[i] != 0) {
                a_state[i] = ARROW_FREE;
                continue;
            }
            if (kind == ARR_DRILL && a_bounce[i] > 0 && c1 >= COL_SOLID) {
                if ((adv_b13_mask & 1) &&
                    (dir == TILE_DRILL_SW || (!adv_custom_chr && dir == TILE_TARGET))) {
                    zp_i = i;
                    zp_st = dir;
                    bank_call_b9(9);
                }
                if (a_bounce[i] == 3) {
                    a_bounce[i] = 2;
                    if (!adv.boss_lock && a_px[i] < 248 && a_py[i] < 232) {
                        SPAWN_VFX(a_px[i], a_py[i], VFX_DRILL_BORE, 8);
                    }
                    play_sfx_b1(SFX_BREAK);
                }
                continue;
            }
            if (c1 >= COL_SOLID || c1 == COL_SPIKE ||
                (a_vy[i] > 0 && ((ay - ARENA_Y_TOP) & 7) <= 3)) {
                if (adv_custom_chr && (adv_b13_mask & 1) &&
                    (dir == TILE_DRILL_SW || dir == TILE_PRISM_SW)) {
                    zp_i = i;
                    zp_st = dir;
                    bank_call_b9(9);
                }
                if (kind == ARR_LASER && a_bounce[i] > 0 && c1 >= COL_SOLID) {
                    unsigned char mask = 0;
                    a_bounce[i]--;
                    if (adv_col_at(old_x, ay) < COL_SOLID) { a_vx[i] = -a_vx[i]; mask = 1; }
                    if (adv_col_at(ax, old_y) < COL_SOLID) { a_vy[i] = -a_vy[i]; mask |= 2; }
                    if (mask == 0) { a_vx[i] = -a_vx[i]; a_vy[i] = -a_vy[i]; }
                    adv_ax[i] = old_x;
                    adv_ay[i] = old_y;
                    a_py[i] = adv_clip_sy(old_y, cam1);
                    dir = (a_vy[i] < -24) ? ((a_vx[i] > 24) ? DIR_NE : ((a_vx[i] < -24) ? DIR_NW : DIR_N)) :
                          ((a_vy[i] > 24) ? ((a_vx[i] > 24) ? DIR_SE : ((a_vx[i] < -24) ? DIR_SW : DIR_S)) :
                                            ((a_vx[i] >= 0) ? DIR_E : DIR_W));
                    a_dir[i] = dir;
                    if (!adv.boss_lock && a_px[i] < 248 && a_py[i] < 232) {
                        SPAWN_VFX(a_px[i], a_py[i], VFX_PRISM_BOUNCE, 10);
                    }
                    play_sfx_b1(SFX_CLANG);
                    continue;
                }
                if (c1 == COL_CRACKED) {
                    unsigned char cc = (unsigned char)(ax >> 3);
                    unsigned char cr = (unsigned char)((ay - ARENA_Y_TOP) >> 3);
                    arena_map[adv_row_off_b1(cr) + cc] = TILE_EMPTY;
                    if ((unsigned int)((ax + 7) - cam0) < 279) {
                        if (can_emit && vpos <= 12) {
                            vpos = adv_emit_tile_clear(vbuf, vpos, cc, cr);
                        } else if (adv.crack_q_cnt < 8) {
                            adv.crack_q_c[adv.crack_q_cnt] = cc;
                            adv.crack_q_r[adv.crack_q_cnt] = cr;
                            adv.crack_q_cnt++;
                        }
                    }
                    play_sfx_b1(SFX_BREAK);
                } else if (!adv_custom_chr && ay >= ARENA_Y_TOP &&
                           arena_map[adv_row_off_b1((unsigned char)((ay - ARENA_Y_TOP) >> 3)) + (unsigned char)(ax >> 3)] == TILE_TARGET) {
                    bank_call_b9(9);
                }
                if (kind == ARR_BOMB) {
                    /* Stick to wall & tick down 16 frames with sizzling fuse before detonating */
                    a_state[i] = ARROW_STUCK;
                    a_age[i] = 0;
                    a_vx[i] = 0;
                    a_vy[i] = 0;
                    play_sfx_b1(SFX_STICK);
                    continue;
                }
                if (kind == ARR_BOLT) {
                    adv_area_hit(ax, ay, 0);
                } else if (kind == ARR_BRAMBLE) {
                    adv_br_pend = 1;
                } else if (kind == ARR_LASER && !adv.boss_lock && a_px[i] < 248 && a_py[i] < 232) {
                    SPAWN_VFX(a_px[i], a_py[i], VFX_PRISM_SHAT, 12);
                }
                a_state[i] = ARROW_STUCK;
                a_age[i] = 0;
                a_vx[i] = 0;
                a_vy[i] = 0;
                play_sfx_b1(SFX_STICK);
            }
        } else if (kind == ARR_DRILL && a_bounce[i] == 2) {
            a_bounce[i] = 0;
            if (!adv.boss_lock && a_px[i] < 248 && a_py[i] < 232) {
                SPAWN_VFX(a_px[i], a_py[i], VFX_DRILL_BORE, 12);
            }
            play_sfx_b1(SFX_BREAK);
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

void adv_step_b1(unsigned char *vbuf) {
    unsigned char i, vpos = 0;
    unsigned int target_cam;
    /* VRAM publish gate: while the NMI has not yet applied the previous
       unit (adv_vram_ack != adv_vram_seq: an overrun NMI landed before last
       frame's set), produce nothing new and do not advance the streamers.
       Just re-arm the same buffer below so the NMI still picks it up.
       Building over the unapplied unit while last_* moves past it is what
       used to leave permanently stale tiles on tall stages. */
    unsigned char vram_ok = (adv_vram_ack == adv_vram_seq);
    signed int target_camy, max_camy;
    unsigned char cam_col;
    unsigned char tall = (adv.rows > 26);

    adv_c_cols = adv.cols;
    adv_c_lock = adv.boss_lock;
    adv_c_bcol = adv.boss_col;
    adv_c_rows = adv.rows;

    adv.time_sub++;
    if (adv.time_sub >= 60) {
        adv.time_sub = 0;
        if (adv.time_sec < 255) adv.time_sec++;
    }

    adv_step_player();

    /* Checkpoints (chk1, chk2, chk3) are ticked in BANK13 (adv_celeste_step_b13). */
    if (adv.chk_anim > 0) adv.chk_anim--;

    /* Zone 0 exit portal -> Area 2 transition (clear = 2). Portal is always in the final 32 cols. */
    if (adv.has_portal && !adv.clear && p_alive[0] && fast_adv_portal_chk_b1()) {
        adv.clear = 2;
        p_vx[0] = 0;
        p_vy[0] = 0;
        p_draw[0] = 0;
        p_duck[0] = 0;
        puff_x[0] = (unsigned char)(p_px[0] + 6);
        puff_y[0] = (unsigned char)(p_py[0] + PLR_H);
        puff_tmr[0] = PUFF_FRAMES;
        mmc1_set_chr1(20);
        play_sfx_b1(SFX_POWERUP);
    }

    /* 2D camera follow (locks when the player enters the boss arena rect;
       flat keeps the old x-only rule, tall adds the vertical band so shafts
       below the arena cannot lock it). Falls chase down fast so the landing
       stays framed; climbs ease up so jumps stay readable.
       Tall cam_y is fine (eased, never quantized): the streamer works on
       tile crossings and the scroll gate clamps to the resident window,
       so sub-tile offsets stay correct. The target stays tile-aligned so
       the camera settles exactly on the grid (no permanent offset). */
    if (!adv.boss_lock) {
        unsigned int max_cx = ((unsigned int)adv.cols << 3) - 256;
        target_cam = (adv.px > 104) ? (adv.px - 104) : 0;
        if (target_cam > max_cx) target_cam = max_cx;
        if (!adv.has_portal && target_cam >= adv.boss_cam_x &&
            (!tall || (adv.px >= (unsigned int)adv.boss_col * 8 + 8 &&
                        adv.py >= adv.boss_floor_y - 214 &&
                        adv.py <= adv.boss_floor_y - 12))) {
            target_cam = adv.boss_cam_x;
            adv.boss_lock = 1;
            adv_c_lock = 1;
            adv.boss_active = 1;
            pup_msg_tmr = 0;
            {
                static const unsigned char b1_boss_chr1[18] = {
                    1, 1, 1, 8, 1, 1, 1, 8, 2, 3, 4, 5, 11, 12, 24, 25, 26, 27
                };
                static const unsigned char b1_hero_r2[4] = { 52, 84, 88, 92 };
                unsigned char c1 = (adv.boss_type < 18) ? b1_boss_chr1[adv.boss_type] : 1;
                mmc1_set_chr1(c1);
                mmc3_set_r2(b1_hero_r2[adv_hero & 3]);
                if (adv.boss_type == BOSS_GASHADOKURO) {
                    adv_custom_chr = 0;
                    MMC1_SET_CHR0(6);
                } else if (adv.boss_type == BOSS_OROCHI_FULL) {
                    adv_custom_chr = 0;
                    MMC1_SET_CHR0(9);
                } else if (adv_custom_chr && adv.rows <= 26 && c1 == 1) {
                    *(volatile unsigned char *)0x8000 = 5;
                    *(volatile unsigned char *)0x8001 = 253;
                }
            }
            if (adv.boss_type >= BOSS_YUKIONNA) {
                for (i = 0; i < MAX_ADV_ENEMIES; i++) adv.en_type[i] = EN_NONE;
                adv.boss_drop = 0;
            }
            hud_dirty |= 2;
        }
        if (target_cam > adv.cam_x + 4) adv.cam_x += 4;
        else if (target_cam + 4 < adv.cam_x) adv.cam_x -= 4;
        else adv.cam_x = target_cam;
        if (tall) {
            max_camy = ((signed int)adv.rows * 8 - 216) & ~7;
            target_camy = (adv.py > 120) ? (signed int)(adv.py - 120) : (signed int)ARENA_Y_TOP;
            if (target_camy < (signed int)ARENA_Y_TOP) target_camy = (signed int)ARENA_Y_TOP;
            if (target_camy > max_camy) target_camy = max_camy;
            if (target_camy > (signed int)adv.cam_y) {
                unsigned int d = (unsigned int)(target_camy - (signed int)adv.cam_y);
                adv.cam_y += (d > 4) ? 4 : d;
            } else if ((signed int)adv.cam_y > target_camy) {
                unsigned int d = (unsigned int)((signed int)adv.cam_y - target_camy);
                adv.cam_y -= (d > 4) ? 4 : d;
            }
        }
    } else {
        if (adv.cam_x < adv.boss_cam_x) {
            adv.cam_x += 4;
            if (adv.cam_x > adv.boss_cam_x) adv.cam_x = adv.boss_cam_x;
        }
        /* Boss-chamber slide eases like play (4px); exact arrival keeps the
           cam_x == boss_cam_x fast path and banner bands aligned. */
        if (adv.cam_y < adv.boss_cam_y) {
            adv.cam_y += 4;
            if (adv.cam_y > adv.boss_cam_y) adv.cam_y = adv.boss_cam_y;
        } else if (adv.cam_y > adv.boss_cam_y + 4) {
            adv.cam_y -= 4;
            if (adv.cam_y < adv.boss_cam_y) adv.cam_y = adv.boss_cam_y;
        } else adv.cam_y = adv.boss_cam_y;
    }

    /* Update screen-relative caches for player, arrows, particles */
    p_px[0] = adv_clip_sx(adv.px, adv.cam_x);
    p_py[0] = adv_clip_sy(adv.py, adv.cam_y);

    vpos = adv_step_arrows(vbuf, vpos, vram_ok);
    /* Enemies/hazards/pickups/boss + tall streamer live in BANK5: one switch
       pair covers both (streamer moved before the px/py cache; it touches
       only vbuf/last_*, so the cache still sees actor-spawned arrows). */
    if (tall) {
        vpos = bank_adv_work(vbuf, vpos, vram_ok);
    } else {
        bank_adv_actors();
    }
    if (adv.boss_lock) {
        if (adv.boss_type == BOSS_TSUCHIGUMO) bank_step_ninjas_b6();
    } else if ((adv_b13_mask & 0x20) && (unsigned char)(adv.cam_x >> 3) == adv.last_cam_col &&
               (!tall || (unsigned char)((adv.cam_y >> 3) - ARENA_ROW_OFF) == adv.last_cam_row)) {
        bank_step_ninjas_b6();
    }

    if (adv.boss_lock && adv.cam_x == adv.boss_cam_x) {
        fast_step_particles();
    } else {
        fast_adv_sync_screen(tall);
    }

    /* Tall stages stream pending rows/columns (BANK5); flat stages stream
       one nametable column when the camera crosses an 8px tile boundary.
       Skipped entirely while the previous unit is unapplied (see above). */
    if (vram_ok) {
        if (!tall) {
            cam_col = (unsigned char)(adv.cam_x >> 3);
            if (cam_col > adv.last_cam_col) {
                adv.last_cam_col++;
                if (adv.last_cam_col + 33 < adv.cols) {
                    vpos = fast_adv_col_stream(vbuf, vpos, (unsigned char)(adv.last_cam_col + 33));
                }
            } else if (cam_col < adv.last_cam_col) {
                adv.last_cam_col--;
                vpos = fast_adv_col_stream(vbuf, vpos, adv.last_cam_col);
            }
        }

        if ((hud_dirty & 0x7F) && vpos <= 56) {
            hud_dirty = 0;
            vpos = adv_append_hud(vbuf, vpos);
        } else if (hud_dirty & 0x80) {
            hud_dirty = 1;
        }
    }

    if (vpos > 0) {
        vbuf[vpos] = NT_UPD_EOF;
        set_vram_update(vbuf);
        if (vram_ok) adv_vram_seq++;
    }

    /* Celeste/SMB mechanics (crumble/ice work in boss rooms too; springs/hazards/chk outside boss lock) */
    if ((adv.boss_lock && (adv_b13_mask & 1)) ||
        (!adv.boss_lock && ((adv_b13_mask & 0xCF) ||
        (!(adv.chk_hit & 1) && adv.chk_x && adv.px + PLR_W >= adv.chk_x) ||
        (!(adv.chk_hit & 2) && adv.chk2_x && adv.px + PLR_W >= adv.chk2_x) ||
        (!adv_chk3_hit && adv_chk3_x && adv.px + PLR_W >= adv_chk3_x)))) {
        i = adv_on_ice;
        bank_call_b13(1);
        if (adv_custom_chr == 7) adv_on_ice = i;
    }

    /* Slopes, ladders, falling debris, custom checkpoint/cloud/water anims in ONE BANK11 switch.
       Skip switch on stages with no slopes/ladders (Hell biome 7-9) when no anim/debris is due. */
    if (adv_custom_chr &&
        (adv_rbounds[2] < adv_rbounds[5] || brk_active ||
         ((frame_cnt & 7) == 5) || ((frame_cnt & 7) == 1) || ((frame_cnt & 3) == 3))) {
        bank_call_b11(3);
    }

    /* While unconfirmed, vbuf is left untouched and stays armed (the loop
       top deliberately does not clear it), so the NMI still picks up the
       pending unit on a later frame. */
}
