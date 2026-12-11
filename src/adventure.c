#include "game.h"
#include "sfx.h"
#include "adv_common.h"

/* Bank 1: Adventure Mode Runtime — Sidescrolling Parkour, 3-HP Combat, Enemies & End Bosses */

typedef char adv_state_fits[0x141 - sizeof(AdvState)];
/* Guard exact AdvState byte size (276B) matching offsets in tools/verify_rom.lua */
typedef char adv_state_sz_lo[1 + sizeof(AdvState) - 276];
typedef char adv_state_sz_hi[1 + 276 - sizeof(AdvState)];

/* Arrow/particle world coords (ADV_BSS; moved out of AdvState for WRAM room) */
unsigned int adv_ax[MAX_ARROWS];
unsigned int adv_ay[MAX_ARROWS];
unsigned int adv_pwx[MAX_PARTICLES];
unsigned int adv_pwy[MAX_PARTICLES];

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

/* One shared body, called ~15x per frame: keep it a function in this bank. */
static void adv_spawn_particle(unsigned int wx, unsigned int wy, unsigned char tile, unsigned char pal) {
    ADV_SPAWN_PARTICLE(wx, wy, tile, pal);
}

/* Exported for BANK5 actors: player damage mutates the camera/checkpoint
   state owned by this bank, so they call back in rather than duplicate it. */
void adv_hurt_player_b1(unsigned char is_pit);
void adv_hurt_player_b1(unsigned char is_pit) {
    if (!p_alive[0]) return;
    if (adv_godmode) {
        /* GODMODE YES: player can't die. Pits still rescue to the safe
           ledge (otherwise the fall would never resolve); hits just grant
           brief invulnerability with no HP loss. */
        if (is_pit) {
            adv.px = adv.safe_x;
            adv.py = adv.safe_y;
            {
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
    if (!is_pit && p_invuln[0] > 0) return;

    if (!is_pit && p_shield[0]) {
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
            {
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
        adv_spawn_particle(adv.px + 4, adv.py + 4, SPR_PUFF_L, 0);
        adv_spawn_particle(adv.px, adv.py, SPR_PUFF_S, 0);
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

/* Tall sprite HUD (BANK1: BANK2 is nearly full). Hearts/ammo pinned
   top-left, stage number top-right, boss bar under it while locked.
   Called once per frame via the bank_adv_hud wrapper (fixed bank). */
#define ADV_PUT_SPR(sx, sy, tile, attr) do { \
    zp_sx = (sx); zp_sy = (sy); zp_st = (tile); zp_sa = (attr); \
    fast_spr(); \
} while (0)

void adv_draw_hud_b1(void) {
    unsigned char i, n, m, stg, tens, ones;
    for (i = 0; i < ADV_MAX_HP; i++) {
        ADV_PUT_SPR((unsigned char)(8 + (i << 3)), 8, (i < adv.hp) ? SPR_HEART : SPR_HUD_NONE, 0);
    }
    n = (p_ammo[0] > MAX_AMMO) ? MAX_AMMO : p_ammo[0];
    for (i = 0; i < MAX_AMMO; i++) {
        ADV_PUT_SPR((unsigned char)(44 + (i << 3)), 8, (i < n) ? SPR_HUD_AMMO : SPR_AMMO_EMPTY, 0);
    }
    /* Stage number, two digits, gold palette so it reads as info, not HP. */
    stg = (unsigned char)(adv.stage + 1);
    tens = (stg >= 10) ? 1 : 0;
    ones = (unsigned char)(stg - (tens ? 10 : 0));
    ADV_PUT_SPR(232, 16, (unsigned char)(SPR_DIGIT_BASE + tens), 3);
    ADV_PUT_SPR(240, 16, (unsigned char)(SPR_DIGIT_BASE + ones), 3);
    if (adv.boss_lock && adv.boss_active && adv.boss_hp > 0) {
        /* Two rows of 8: 12 max-HP (Yukimura) on one scanline would exceed
           the 8-sprites-per-scanline limit and flicker/drop. */
        m = (adv.boss_max_hp > 12) ? 12 : adv.boss_max_hp;
        for (i = 0; i < m; i++) {
            unsigned char bx = (i < 8) ? (unsigned char)(248 - (i << 3))
                                      : (unsigned char)(248 - ((i - 8) << 3));
            ADV_PUT_SPR(bx, (i < 8) ? 17 : 25, (i < adv.boss_hp) ? SPR_HEART : SPR_HUD_NONE, 0);
        }
    }
}

static unsigned char adv_append_hud(unsigned char *vbuf, unsigned char pos) {
    unsigned char i;
    /* Tall stages draw the HUD as sprites; nothing to append to VRAM. */
    if (adv.rows > 26) return pos;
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
    unsigned char t, c1, c2;
    unsigned int yt, yb, py = adv.py, prev_b;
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
            if (adv_fire_arrow_b1(0, adv.px + (PLR_W >> 1), py + (PLR_H >> 1) - 1, p_aim[0], kind)) {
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
        if (!t && p_drop[0] == 0 && (c1 == COL_ONEWAY || c2 == COL_ONEWAY)) {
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

    p_subx[0] = subx;
    p_suby[0] = suby;
    p_vx[0] = vx;
    p_vy[0] = vy;
    adv.py = py;
    p_py[0] = adv_clip_sy(py, adv.cam_y);
    p_ground[0] = gnd;
    p_wall[0] = wall;
    p_draw[0] = draw;
    p_anim[0]++;

    /* Save safe ledge checkpoint & pit check only outside locked boss chamber */
    c1 = adv_col_at(adv.px + 3, py + PLR_H - 2);
    if (!adv.boss_lock) {
        if (gnd && adv_col_at(adv.px + 6, py + PLR_H + 1) >= COL_SOLID &&
            c1 != COL_SPIKE &&
            adv_col_at(adv.px + 9, py + PLR_H - 2) != COL_SPIKE) {
            adv.safe_x = adv.px;
            adv.safe_y = py;
        }
        if (py >= (unsigned int)adv.rows * 8 + 8 &&
            adv_col_at(adv.px + 6, (unsigned int)adv.rows * 8 + 20) == COL_EMPTY) {
            adv_hurt_player_b1(1);
            return;
        }
    }

    /* Spike check (3 HP system, hurts 1 HP & bounces up) */
    if (p_invuln[0] == 0) {
        if (c1 == COL_SPIKE ||
            adv_col_at(adv.px + PLR_W - 4, py + PLR_H - 2) == COL_SPIKE ||
            adv_col_at(adv.px + (PLR_W >> 1), py + 3) == COL_SPIKE) {
            adv_hurt_player_b1(0);
            return;
        }
    }
}

static void adv_bomb_splash(unsigned int bx, unsigned int by) {
    unsigned char k;
    for (k = 0; k < MAX_ADV_ENEMIES; k++) {
        if (adv.en_type[k] == EN_NONE) continue;
        if ((unsigned int)(bx + 24 - adv.en_x[k]) <= 48 && ABS_DIFF16_LT(by, adv.en_y[k] + 4, 24)) {
            adv.en_type[k] = EN_NONE;
            adv_spawn_particle(adv.en_x[k], adv.en_y[k], SPR_PUFF_L, 2);
        }
    }
    adv_spawn_particle(bx, by, SPR_BLAST, 0);
    play_sfx_b1(SFX_BOMB);
}

static unsigned char adv_emit_tile_clear(unsigned char *vbuf, unsigned char vpos, unsigned char cc, unsigned char cr) {
    unsigned int cadr;
    if (adv.rows > 26) {
        /* Tall maps: world row cr lives at NT row (cr+3)%30. */
        unsigned char R = (unsigned char)((cr + ARENA_ROW_OFF) % 30);
        cadr = ((cc & 32) ? NAMETABLE_B : NAMETABLE_A) + (((unsigned int)R) << 5) + (cc & 31);
    } else {
        cadr = ((cc & 32) ? NAMETABLE_B : NAMETABLE_A) + (((unsigned int)(cr + ARENA_ROW_OFF)) << 5) + (cc & 31);
    }
    vbuf[vpos++] = (unsigned char)(cadr >> 8);
    vbuf[vpos++] = (unsigned char)(cadr & 0xFF);
    vbuf[vpos++] = TILE_EMPTY;
    return vpos;
}

static unsigned char adv_step_arrows(unsigned char *vbuf, unsigned char vpos, unsigned char can_emit) {
    unsigned char i, k, vi, dir, kind, c1;
    unsigned char vis_en[MAX_ADV_ENEMIES];
    unsigned char vis_cnt = 0, vis_built = 0;
    unsigned char any_stuck_onscreen = 0;
    unsigned int old_x, ax, ax3, cam0 = adv.cam_x, cam1 = adv.cam_y, px0 = adv.px;
    unsigned int world_w = (unsigned int)adv.cols << 3;
    unsigned int world_b = ((unsigned int)adv.rows << 3) + 24;
    unsigned int old_y, ay, py0 = adv.py;

    /* Flush any deferred cracked-tile nametable clears from earlier high-traffic frames.
       When the previous vram unit is still unapplied (!can_emit), leave the
       queue alone: popping here would overwrite the pending unit. */
    while (can_emit && adv.crack_q_cnt > 0 && vpos <= 12) {
        unsigned char qi = --adv.crack_q_cnt;
        unsigned char qc = adv.crack_q_c[qi];
        if ((unsigned int)((((unsigned int)qc << 3) + 7) - cam0) < 279) {
            vpos = adv_emit_tile_clear(vbuf, vpos, qc, adv.crack_q_r[qi]);
        }
    }

    for (i = 0; i < MAX_ARROWS; i++) {
        if (a_state[i] == ARROW_FREE) continue;
        ax = adv_ax[i];
        ay = adv_ay[i];

        if (a_state[i] == ARROW_STUCK) {
            if (a_age[i] != 255) a_age[i]++;
            if ((unsigned int)(ax + 8 - cam0) >= 272 || ay < cam1 || ay >= cam1 + 240 || a_age[i] >= 240) {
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
                ABS_DIFF16_LT(ay, py0 + 7, 12)) {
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
            signed int sy = (signed int)a_suby[i] + a_vy[i];
            unsigned int nx = (unsigned int)((signed int)ax + (sx >> 4));
            unsigned int ny = (unsigned int)((signed int)ay + (sy >> 4));
            unsigned int rdx = (unsigned int)(nx + 16 - cam0);
            unsigned int rdy = (unsigned int)(ny + 8 - cam1);
            a_subx[i] = (unsigned char)(sx & 0x0F);
            a_suby[i] = (unsigned char)(sy & 0x0F);

            if (nx >= world_w || ny < ARENA_Y_TOP || ny >= world_b ||
                rdx >= 296 || rdy >= 248) {
                a_state[i] = ARROW_FREE;
                continue;
            }
            ax = nx;
            ay = ny;
            adv_ax[i] = nx;
            adv_ay[i] = ny;
            a_px[i] = (rdx >= 16 && rdx < 272) ? (unsigned char)(rdx - 16) : 255;
            a_py[i] = (rdy >= 8) ? (unsigned char)(rdy - 8) : 255;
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
                adv_hurt_player_b1(0);
                continue;
            }
        }

        /* Player arrows hit Enemies (skipped in locked boss chambers) */
        if (a_owner[i] == 0) {
            unsigned char hit_en = 0;
            if (!adv.boss_lock) {
                if (!vis_built) {
                    vis_built = 1;
                    for (k = 0; k < MAX_ADV_ENEMIES; k++) {
                        if (adv.en_type[k] != EN_NONE &&
                            (unsigned int)(adv.en_x[k] + 32 - cam0) < 352) {
                            vis_en[vis_cnt++] = k;
                        }
                    }
                }
                ax3 = ax + 3;
                for (vi = 0; vi < vis_cnt; vi++) {
                    k = vis_en[vi];
                    if (adv.en_type[k] == EN_NONE) continue;
                    if ((unsigned int)(ax3 - adv.en_x[k]) <= 13 &&
                        ABS_DIFF16_LT(ay, adv.en_y[k] + 4, 8)) {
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

            /* Player arrows hit End Boss (Gashadokuro: HEAD ONLY weak point, body armored) */
            if (adv.boss_lock && adv.boss_active && adv.boss_hp > 0 && adv.boss_type == BOSS_GASHADOKURO) {
                if (ax >= adv.boss_cam_x + 170 && ax <= adv.boss_cam_x + 218 && ay >= 32 && ay <= 112) {
                    if (adv.boss_inv == 0) {
                        unsigned char dmg = (kind == ARR_BOMB) ? 2 : 1;
                        if (adv.boss_hp > dmg) adv.boss_hp -= dmg;
                        else adv.boss_hp = 0;
                        adv.boss_inv = 20;
                        hud_dirty |= 2;
                        shake_tmr = 6;
                        adv_spawn_particle(ax - 4, ay - 4, (kind == ARR_BOMB) ? SPR_BLAST : SPR_SPARK, 3);
                        play_sfx_b1((kind == ARR_BOMB) ? SFX_BOMB : SFX_BREAK);
                        a_state[i] = ARROW_STUCK;
                        adv_ax[i] = adv.boss_cam_x + 116;
                        adv_ay[i] = adv.boss_floor_y - 4;
                        a_px[i] = adv_clip_sx(adv_ax[i], cam0);
                        a_py[i] = adv_clip_sy(adv_ay[i], cam1);
                        a_vx[i] = 0; a_vy[i] = 0; a_age[i] = 0; a_kind[i] = ARR_NORMAL;
                        if (adv.boss_hp == 0) {
                            adv.boss_active = 0;
                            adv.clear = 1;
                            for (k = 0; k < MAX_ADV_ENEMIES; k++) adv.en_type[k] = EN_NONE;
                            adv_spawn_particle(adv.boss_cam_x + 188, 64, SPR_PUFF_L, 3);
                            play_sfx_b1(SFX_WIN);
                        }
                        continue;
                    }
                } else if (ay > 112 && ay < 200 &&
                           ax >= adv.boss_cam_x + ((ay <= 136) ? 176 : 152)) {
                    /* Armored giant ribcage/arms/legs: bounce arrow back onto open floor */
                    a_vx[i] = -24;
                    a_vy[i] = -36;
                    a_dir[i] = DIR_NW;
                    a_age[i] = 20;
                    adv_ax[i] = ax - 4;
                    a_px[i] = adv_clip_sx(adv_ax[i], cam0);
                    adv_spawn_particle(ax - 2, ay - 4, SPR_SPARK, 0);
                    play_sfx_b1(SFX_CLANG);
                    continue;
                }
            } else if (adv.boss_lock && adv.boss_active && adv.boss_hp > 0 && adv.boss_inv == 0 &&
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
                adv_ay[i] = adv.boss_floor_y - 4;
                a_py[i] = adv_clip_sy(adv_ay[i], adv.cam_y);
                a_vx[i] = 0; a_vy[i] = 0; a_age[i] = 0; a_kind[i] = ARR_NORMAL;
                if (adv.boss_hp == 0) {
                    adv.boss_active = 0;
                    adv.clear = 1;
                    if (adv.boss_type >= BOSS_YUKIONNA) {
                        for (k = 0; k < MAX_ADV_ENEMIES; k++) adv.en_type[k] = EN_NONE;
                    }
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
                    adv_ax[i] = old_x;
                    adv_ay[i] = old_y;
                    a_py[i] = adv_clip_sy(old_y, cam1);
                    dir = (a_vy[i] < -24) ? ((a_vx[i] > 24) ? DIR_NE : ((a_vx[i] < -24) ? DIR_NW : DIR_N)) :
                          ((a_vy[i] > 24) ? ((a_vx[i] > 24) ? DIR_SE : ((a_vx[i] < -24) ? DIR_SW : DIR_S)) :
                                            ((a_vx[i] >= 0) ? DIR_E : DIR_W));
                    a_dir[i] = dir;
                    play_sfx_b1(SFX_CLANG);
                    continue;
                }
                if (c1 == COL_CRACKED) {
                    unsigned char cc = (unsigned char)(ax >> 3);
                    unsigned char cr = (unsigned char)((ay - ARENA_Y_TOP) >> 3);
                    if (adv.rows > 26) arena_map[((unsigned int)cr << ((adv.cols > 64) ? 7 : 6)) + cc] = TILE_EMPTY;
                    else arena_map[((unsigned int)cr << 8) + cc] = TILE_EMPTY;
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

    /* Two Mario-style checkpoint flag triggers (chk_hit bit 0 = chk1, bit 1 = chk2). */
    if (adv.chk_anim > 0) adv.chk_anim--;
    if (p_alive[0] && adv.chk_hit != 3) {
        if (!(adv.chk_hit & 1) && adv.chk_x) {
            unsigned int fx = adv.chk_x, fy = adv.chk_y;
            if (tall ? (adv.px + PLR_W >= fx && adv.px <= fx + 16 &&
                        adv.py + PLR_H >= fy - 8 && adv.py <= fy + 16)
                     : (adv.px + PLR_W >= fx)) {
                adv.chk_hit |= 1;
                adv.chk_anim = 14;
                adv_cp_active = 1;
                adv_cp_stage = adv.stage;
                adv_cp_zone = adv.zone;
                adv_cp_x = fx;
                adv_cp_y = fy;
                adv.safe_x = fx;
                adv.safe_y = fy;
                adv_spawn_particle(fx + 4, fy - 6, SPR_SPARK, 3);
                adv_spawn_particle(fx + 4, fy + 2, SPR_SPARK, 0);
                play_sfx_b1(SFX_POWERUP);
            }
        }
        if (!(adv.chk_hit & 2) && adv.chk2_x) {
            unsigned int fx = adv.chk2_x, fy = adv.chk2_y;
            if (tall ? (adv.px + PLR_W >= fx && adv.px <= fx + 16 &&
                        adv.py + PLR_H >= fy - 8 && adv.py <= fy + 16)
                     : (adv.px + PLR_W >= fx)) {
                adv.chk_hit |= 2;
                adv.chk_anim = 14;
                adv_cp_active = 1;
                adv_cp_stage = adv.stage;
                adv_cp_zone = adv.zone;
                adv_cp_x = fx;
                adv_cp_y = fy;
                adv.safe_x = fx;
                adv.safe_y = fy;
                adv_spawn_particle(fx + 4, fy - 6, SPR_SPARK, 3);
                adv_spawn_particle(fx + 4, fy + 2, SPR_SPARK, 0);
                play_sfx_b1(SFX_POWERUP);
            }
        }
    }

    /* Zone 0 exit portal -> Area 2 transition (clear = 2) */
    if (adv.has_portal && !adv.clear && p_alive[0]) {
        unsigned int pxm = adv.px + (PLR_W >> 1);
        unsigned int pym = adv.py + (PLR_H >> 1);
        if (adv_col_at(pxm, pym) == COL_PORTAL ||
            adv_col_at(adv.px + 2, pym) == COL_PORTAL ||
            adv_col_at(adv.px + PLR_W - 3, pym) == COL_PORTAL) {
            adv.clear = 2;
            play_sfx_b1(SFX_POWERUP);
        }
    }

    /* 2D camera follow (locks when the player enters the boss arena rect;
       flat keeps the old x-only rule, tall adds the vertical band so shafts
       below the arena cannot lock it). Falls chase down fast so the landing
       stays framed; climbs ease up so jumps stay readable.
       Tall cam_y is fine (eased, never quantized): the streamer works on
       tile crossings and the scroll gate clamps to the resident window,
       so sub-tile offsets stay correct. The target stays tile-aligned so
       the camera settles exactly on the grid (no permanent offset). */
    max_camy = ((signed int)adv.rows * 8 - 216) & ~7;
    /* Flat stages are shorter than the 216px view: no vertical scroll range.
       Without this the negative max drags target_camy below 0 (cam_y=-8). */
    if (max_camy < 0) max_camy = 0;
    if (!adv.boss_lock) {
        target_cam = (adv.px > 104) ? (adv.px - 104) : 0;
        if (target_cam > (unsigned int)adv.cols * 8 - 256) target_cam = (unsigned int)adv.cols * 8 - 256;
        target_camy = (adv.py > 120) ? (signed int)(adv.py - 120) : 0;
        if (target_camy > max_camy) target_camy = max_camy;
        /* Flat view never scrolls vertically (sprite-0 split); tall view never
           shows above world row 0. */
        if (target_camy < (tall ? (signed int)ARENA_Y_TOP : 0))
            target_camy = tall ? (signed int)ARENA_Y_TOP : 0;
        if (!tall) target_camy &= ~7;
        if (target_camy > max_camy) target_camy = max_camy;
        /* Tall boss_cam_x is 0, so the x test always passes there: also
           require the player to have reached the arena (past the lock band)
           so shaft platforms below the arena cannot trigger the lock (which
           would embed the player, as every column < boss_col then reads
           solid). */
        if (!adv.has_portal && target_cam >= adv.boss_cam_x &&
            (!tall || (adv.px >= (unsigned int)adv.boss_col * 8 &&
                        (signed int)adv.py + PLR_H >= (signed int)adv.boss_floor_y - 200 &&
                        (signed int)adv.py <= (signed int)adv.boss_floor_y + 8))) {
            target_cam = adv.boss_cam_x;
            adv.boss_lock = 1;
            adv_c_lock = 1;
            adv.boss_active = 1;
            if (adv.boss_type >= BOSS_YUKIONNA) {
                for (i = 0; i < MAX_ADV_ENEMIES; i++) adv.en_type[i] = EN_NONE;
                adv.boss_drop = 0;
            }
            hud_dirty |= 2;
        }
        if (target_cam > adv.cam_x + 4) adv.cam_x += 4;
        else if (target_cam + 4 < adv.cam_x) adv.cam_x -= 4;
        else adv.cam_x = target_cam;
        /* Tall Y eases at most 4px/frame (never quantized: the streamer and
           the scroll gate below work on tile crossings, so fine offsets
           stay correct). 4px beats MAX_FALL_VY (3.4px) so long falls stay
           framed; the target itself stays tile-aligned so the camera
           settles exactly on the grid (no permanent sub-tile offset). */
        if (tall) {
            if (target_camy > (signed int)adv.cam_y) {
                unsigned int d = (unsigned int)(target_camy - (signed int)adv.cam_y);
                adv.cam_y += (d > 4) ? 4 : d;
            } else if ((signed int)adv.cam_y > target_camy) {
                unsigned int d = (unsigned int)((signed int)adv.cam_y - target_camy);
                adv.cam_y -= (d > 4) ? 4 : d;
            }
        } else if (target_camy > (signed int)adv.cam_y) {
            adv.cam_y += 8;
            if ((signed int)adv.cam_y > target_camy) adv.cam_y = (unsigned int)target_camy;
        } else if ((signed int)adv.cam_y > target_camy + 8) {
            adv.cam_y -= 8;
            if ((signed int)adv.cam_y < target_camy) adv.cam_y = (unsigned int)target_camy;
        } else adv.cam_y = (unsigned int)target_camy;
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

    if (adv.boss_lock && adv.cam_x == adv.boss_cam_x) {
        fast_step_particles();
    } else {
        unsigned int cam0 = adv.cam_x, cam1 = adv.cam_y, d;
        for (i = 0; i < MAX_ARROWS; i++) {
            if (a_state[i] != ARROW_FREE) {
                d = adv_ax[i] - cam0;
                a_px[i] = (d > 255U) ? 255 : (unsigned char)d;
                d = adv_ay[i] - cam1;
                a_py[i] = (d >= 240U) ? 255 : (unsigned char)d;
            }
        }
        for (i = 0; i < MAX_PARTICLES; i++) {
            if (pt_tmr[i] > 0) {
                pt_tmr[i]--;
                d = adv_pwx[i] - cam0;
                pt_x[i] = (d > 255U) ? 255 : (unsigned char)d;
                d = adv_pwy[i] - cam1;
                pt_y[i] = (d >= 240U) ? 255 : (unsigned char)d;
            }
        }
    }

    /* Tall stages stream pending rows/columns (BANK5); flat stages stream
       one nametable column when the camera crosses an 8px tile boundary.
       Skipped entirely while the previous unit is unapplied (see above). */
    if (vram_ok) {
        if (!tall) {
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
        }

        if (hud_dirty) {
            hud_dirty = 0;
            vpos = adv_append_hud(vbuf, vpos);
        }
    }

    if (vpos > 0) {
        vbuf[vpos] = NT_UPD_EOF;
        set_vram_update(vbuf);
        if (vram_ok) adv_vram_seq++;
    }
    /* While unconfirmed, vbuf is left untouched and stays armed (the loop
       top deliberately does not clear it), so the NMI still picks up the
       pending unit on a later frame. */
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
