/* BANK5: Adventure actors — enemies, moving hazards, pickups and the end-boss
   AI. Split out of src/adventure.c (BANK1) because the world-Y (16-bit)
   conversion pushed a single 16K bank over budget.

   Cross-bank calls go through the fixed-bank wrappers (bank_hurt_player,
   bank_fire_arrow, bank_sfx, bank_adv_col). Tall collision needs no switch
   (fast_adv_col_tall is in this bank); flat collision is the BANK1 asm fast
   path, so it must go through the wrapper -- calling fast_adv_col directly
   while BANK5 is mapped executes garbage and resets the machine. */
#include "game.h"
#include "sfx.h"

/* Tall collision is bank-local here; only flat needs the wrapper. */
#define ADV_COL_IN_BANK5
#include "adv_common.h"

/* fb_tick is defined once below (next to the boss AI that steps it). */

#define adv_hurt_player(is_pit) bank_hurt_player((is_pit))
#define adv_fire_arrow(owner, wx, wy, dir, kind) bank_fire_arrow((owner), (wx), (wy), (dir), (kind))
#define adv_sfx(id) bank_sfx((id))

/* Bank-local particle helper: avoids inlining ADV_SPAWN_PARTICLE (~180B) at every call site */
#undef adv_spawn_particle
static void adv_spawn_particle(unsigned int wx, unsigned int wy, unsigned char tile, unsigned char pal) {
    ADV_SPAWN_PARTICLE(wx, wy, tile, pal);
}

static unsigned char step_to8(unsigned char cur, unsigned char dst, unsigned char spd) {
    if (cur + spd < dst) return (unsigned char)(cur + spd);
    if (cur > dst + spd) return (unsigned char)(cur - spd);
    return dst;
}

static void set_chr0_b5(unsigned char b) { MMC1_SET_CHR0(b); }

/* Closest 8-way aim direction from (ox, oy) toward player center */
static unsigned char adv_aim_8way_to_p1(unsigned int ox, unsigned int oy) {
    signed int sdx = (signed int)(adv.px + 6) - (signed int)ox;
    signed int sdy = (signed int)(adv.py + 7) - (signed int)oy;
    unsigned int adx = (sdx < 0) ? (unsigned int)(-sdx) : (unsigned int)sdx;
    unsigned int ady = (sdy < 0) ? (unsigned int)(-sdy) : (unsigned int)sdy;
    if ((adx >> 1) >= ady) return (sdx >= 0) ? DIR_E : DIR_W;
    if ((ady >> 1) >= adx) return (sdy >= 0) ? DIR_S : DIR_N;
    if (sdy < 0) return (sdx >= 0) ? DIR_NE : DIR_NW;
    return (sdx >= 0) ? DIR_SE : DIR_SW;
}

static void adv_boss_aim_bolt(unsigned char kind) {
    adv_fire_arrow(4, adv.boss_x + 14, adv.boss_y + 14,
        adv_aim_8way_to_p1(adv.boss_x + 16, adv.boss_y + 16), kind);
}

/* Shared terrain-aware platformer physics (walls, gravity, jumps, one-way drops) for on-foot bosses */
static unsigned char adv_enemy_bolts_full(void) {
    unsigned char k, n = 0, lim = (adv.rows > 26) ? 3 : 4;
    for (k = 0; k < MAX_ARROWS; k++) {
        if (a_state[k] == ARROW_FLYING && a_owner[k] != 0 && ++n >= lim) return 1;
    }
    return 0;
}

/* Yuki-Onna 16-way shmup ice shard velocities (4.4 signed fixed point, speed ~1.75 px/f).
   Index 0=E, 2=NE, 4=N, 6=NW, 8=W, 10=SW, 12=S, 14=SE. Y = yuki_vx16[(d + 4) & 15]. */
static const signed char yuki_vx16[16] = {
     28,  26,  20,  11,   0, -11, -20, -26,
    -28, -26, -20, -11,   0,  11,  20,  26
};
#define YUKI_VY16(d) (yuki_vx16[((d) + 4) & 15])

/* Shared scratch locals for custom boss helpers (keeps ADV_BSS tiny under -Cl). */
static unsigned char sp_k, sp_sx, sp_sy, sp_d;
static signed int sp_nx, sp_ny;

static unsigned char boss_alloc_proj(unsigned char kind, unsigned int x4, unsigned int y4,
                                     signed char vx, signed char vy, unsigned char tmr) {
    for (sp_k = 0; sp_k < MAX_ADV_ENEMIES; sp_k++) {
        if (adv.en_type[sp_k] == EN_NONE) {
            adv.en_type[sp_k] = kind;
            adv.en_x[sp_k] = x4;
            adv.en_y[sp_k] = y4;
            adv.en_vx[sp_k] = vx;
            adv.en_vy[sp_k] = vy;
            adv.en_hp[sp_k] = 0;
            adv.en_tmr[sp_k] = tmr;
            return sp_k;
        }
    }
    return 255;
}

/* Spawn one independent ice shard sprite in adv.en_* (reused while boss_lock == 1
   and boss_type == BOSS_YUKIONNA so player MAX_ARROWS slots stay completely free).
   Caller presets sp_nx = (sx << 4), sp_ny = (sy << 4) once per volley. */
static void __fastcall__ yuki_spawn_shard(unsigned char dir16) {
    signed char vx = yuki_vx16[dir16];
    signed char vy = YUKI_VY16(dir16);
    unsigned int ux = (unsigned int)(sp_nx + (vx << 2));
    unsigned int uy = (unsigned int)(sp_ny + (vy << 2));
    if (ux >= (248U << 4) || (unsigned int)(uy - (16U << 4)) >= ((232U - 16U) << 4)) return;
    for (sp_k = 0; sp_k < MAX_ADV_ENEMIES; sp_k++) {
        if (adv.en_type[sp_k] == EN_NONE) {
            adv.en_type[sp_k] = (unsigned char)(dir16 + 1);
            adv.en_x[sp_k] = ux;
            adv.en_y[sp_k] = uy;
            adv.en_vx[sp_k] = vx;
            adv.en_vy[sp_k] = vy;
            adv.en_hp[sp_k] = 0;
            adv.en_tmr[sp_k] = 160;
            return;
        }
    }
}

/* Step all active custom boss projectiles:
   mode 0 = Yuki-Onna shards, 1 = Tsuchigumo curving webs, 2 = Oni wave + diagonal rocks. */
static void adv_step_boss_proj(unsigned char mode) {
    if (mode != 0) {
        for (sp_k = 0; sp_k < MAX_ADV_ENEMIES; sp_k++) {
            sp_d = adv.en_type[sp_k];
            if (sp_d == EN_NONE) continue;
            if (mode == 1 && sp_d >= 2 && (adv.en_tmr[sp_k] & 3) == 0) {
                sp_sx = (unsigned char)(adv.en_x[sp_k] >> 4);
                sp_sy = (unsigned char)(adv.en_y[sp_k] >> 4);
                sp_sx = (sp_sx > p_px[0] + 6) ? (unsigned char)(sp_sx - (p_px[0] + 6))
                                              : (unsigned char)((p_px[0] + 6) - sp_sx);
                sp_sy = (sp_sy > p_py[0] + 7) ? (unsigned char)(sp_sy - (p_py[0] + 7))
                                              : (unsigned char)((p_py[0] + 7) - sp_sy);
                sp_d = (unsigned char)(((unsigned int)sp_sx + (unsigned int)sp_sy) >> 1);
                if (sp_d < adv.en_hp[sp_k]) {
                    sp_nx = (signed int)adv.en_vx[sp_k] + (signed int)(signed char)(adv.en_minx[sp_k] & 0xFF);
                    if (sp_nx > 52) sp_nx = 52;
                    else if (sp_nx < -52) sp_nx = -52;
                    adv.en_vx[sp_k] = (signed char)sp_nx;
                    sp_ny = (signed int)adv.en_vy[sp_k] + (signed int)(signed char)(adv.en_minx[sp_k] >> 8);
                    if (sp_ny > 52) sp_ny = 52;
                    else if (sp_ny < -52) sp_ny = -52;
                    adv.en_vy[sp_k] = (signed char)sp_ny;
                    adv.en_hp[sp_k] = sp_d;
                }
            } else if (mode == 2 && sp_d == 1 && (adv.en_tmr[sp_k] & 3) == 0) {
                /* Oni Club Smash ground wave: cycle 3 animation sprites (0 -> 1 -> 2 -> 0) */
                if (++adv.en_hp[sp_k] >= 3) adv.en_hp[sp_k] = 0;
            }
        }
    }
    sp_d = fast_boss_proj_step(mode);
    if (sp_d & 0x80) {
        if (p_invuln[0] == 0) adv_hurt_player(0);
    }
    sp_d &= 0x7F;
    while (sp_d--) {
        if (p_catch[0] > 0 && p_ammo[0] < MAX_AMMO) {
            p_ammo[0]++;
            p_dash_cd[0] = 0;
            if (p_arrtype[0] == ARR_NORMAL) {
                p_arrtype[0] = ARR_BOLT;
                p_spec_cnt[0] = MAX_AMMO;
            }
            hud_dirty |= 1;
            adv_spawn_particle(adv.px + 2, adv.py + 2, SPR_CATCH2, 1);
            adv_sfx(SFX_CATCH);
        } else if (p_invuln[0] == 0) {
            adv_hurt_player(0);
        }
    }
}

/* Spawn one Oni projectile (kind 1 = 16x16 ground shockwave, kind 2 = diagonal rock). */
static void oni_spawn_proj(unsigned char sx, unsigned char sy, signed char vx, signed char vy, unsigned char kind) {
    boss_alloc_proj(kind, ((unsigned int)sx) << 4, ((unsigned int)sy) << 4, vx, vy, 140);
}

/* Fire 3 Tsuchigumo spider webs toward player: center stays straight on course;
   left & right widen their angle outward as distance to player decreases. */
static void tsuchi_spawn_volley(unsigned char mx, unsigned char my) {
    signed char bvx, bvy, sx0, sy0;
    unsigned char w, d0;
    /* Closest 16-way aim (shift/add only — avoids pulling cc65 mul into FIXED) */
    sp_nx = (signed int)(p_px[0] + 6) - (signed int)mx;
    sp_ny = (signed int)(p_py[0] + 7) - (signed int)my;
    {
        unsigned int adx = (sp_nx < 0) ? (unsigned int)(-sp_nx) : (unsigned int)sp_nx;
        unsigned int ady = (sp_ny < 0) ? (unsigned int)(-sp_ny) : (unsigned int)sp_ny;
        d0 = (unsigned char)((adx + ady) >> 1);
        if (adx >= ((ady << 2) + ady)) sp_d = (sp_nx >= 0) ? 0 : 8;
        else if (ady >= ((adx << 2) + adx)) sp_d = (sp_ny >= 0) ? 12 : 4;
        else {
            if ((adx << 1) > ((ady << 1) + ady)) w = 0;
            else if ((ady << 1) > ((adx << 1) + adx)) w = 2;
            else w = 1;
            if (sp_ny < 0) sp_d = (sp_nx >= 0) ? (unsigned char)(1 + w) : (unsigned char)(7 - w);
            else           sp_d = (sp_nx >= 0) ? (unsigned char)(15 - w) : (unsigned char)(9 + w);
        }
    }
    bvx = yuki_vx16[sp_d];
    bvy = YUKI_VY16(sp_d);
    sp_d = (unsigned char)((sp_d + 4) & 15);
    sx0 = (signed char)(yuki_vx16[sp_d] >> 3);
    sy0 = (signed char)(YUKI_VY16(sp_d) >> 3);
    for (w = 1; w <= 3; w++) {
        signed char ax = (w == 1) ? 0 : ((w == 2) ? sx0 : (signed char)(-sx0));
        signed char ay = (w == 1) ? 0 : ((w == 2) ? sy0 : (signed char)(-sy0));
        if (boss_alloc_proj(w, ((unsigned int)mx) << 4, ((unsigned int)my) << 4,
                            (signed char)(bvx + ax), (signed char)(bvy + ay), 160) < MAX_ADV_ENEMIES) {
            adv.en_minx[sp_k] = ((unsigned int)(unsigned char)ay << 8) | (unsigned char)ax;
            adv.en_hp[sp_k] = d0;
        }
    }
}

static void adv_step_boss_platformer(unsigned char jump_vy) {
    unsigned int min_bx = adv.boss_cam_x + 8;
    unsigned int max_bx = adv.boss_cam_x + 196;
    signed int nx, ny;
    unsigned int xl, xr, old_bot, bot;
    unsigned char c1, c2, hit;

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
            xr = adv.boss_x + 44;
            if (adv_col_at(xr, adv.boss_y + 6) >= COL_SOLID ||
                adv_col_at(xr, adv.boss_y + 40) >= COL_SOLID) {
                adv.boss_x = (xr & 0xFFF8U) - 45;
                if (adv.boss_gnd) { adv.boss_vy = -(signed char)jump_vy; adv.boss_gnd = 0; }
                else adv.boss_vx = -adv.boss_vx;
            }
        } else {
            xl = adv.boss_x + 2;
            if (adv_col_at(xl, adv.boss_y + 6) >= COL_SOLID ||
                adv_col_at(xl, adv.boss_y + 40) >= COL_SOLID) {
                adv.boss_x = (xl & 0xFFF8U) + 6;
                if (adv.boss_gnd) { adv.boss_vy = -(signed char)jump_vy; adv.boss_gnd = 0; }
                else adv.boss_vx = -adv.boss_vx;
            }
        }
    }

    /* Gravity & vertical step (48x48 imposing boss height) */
    if ((frame_cnt & 1) == 0 && adv.boss_vy < 4) adv.boss_vy++;
    old_bot = adv.boss_y + 48;
    ny = (signed int)adv.boss_y + adv.boss_vy;
    if (ny < ARENA_Y_TOP + 8) { ny = ARENA_Y_TOP + 8; adv.boss_vy = 0; }
    if (ny > (signed int)adv.rows * 8 - 16) ny = (signed int)adv.rows * 8 - 16;
    adv.boss_y = (unsigned int)ny;
    adv.boss_gnd = 0;

    xl = adv.boss_x + 6;
    xr = adv.boss_x + 42;
    if (adv.boss_vy < 0) {
        if (adv_col_at(xl, adv.boss_y + 2) >= COL_SOLID ||
            adv_col_at(xr, adv.boss_y + 2) >= COL_SOLID) {
            adv.boss_y = ((((adv.boss_y + 2 - ARENA_Y_TOP) & 0xFFF8U) + ARENA_Y_TOP) + 6);
            adv.boss_vy = 0;
        }
    } else {
        bot = adv.boss_y + 48;
        c1 = adv_col_at(xl, bot);
        c2 = adv_col_at(xr, bot);
        hit = (c1 >= COL_SOLID || c2 >= COL_SOLID);
        if (!hit && adv.boss_drop == 0 && (c1 == COL_ONEWAY || c2 == COL_ONEWAY)) {
            unsigned int ptop = (((bot - ARENA_Y_TOP) & 0xFFF8U) + ARENA_Y_TOP + 4);
            if (old_bot <= ptop) hit = 1;
        }
        if (hit) {
            adv.boss_y = ((((bot - ARENA_Y_TOP) & 0xFFF8U) + ARENA_Y_TOP) - 48);
            adv.boss_vy = 0;
            adv.boss_gnd = 1;
        }
    }

    /* Grounded boss seeks player vertically across arena platforms */
    if (adv.boss_gnd && p_alive[0]) {
        if (adv.py > adv.boss_y + 44 && (frame_cnt & 15) == 0 && adv_col_at(adv.boss_x + 24, adv.boss_y + 49) == COL_ONEWAY) {
            adv.boss_drop = 12;
            adv.boss_gnd = 0;
        } else if (adv.py + 18 < adv.boss_y + 24 && (adv.boss_tmr == 18 || adv.boss_tmr == 34)) {
            adv.boss_vy = -(signed char)jump_vy;
            adv.boss_gnd = 0;
        }
    }
}

/* Rotating-firebar tick counters (uchar, wraps every 256 frames; phase =
   (phase0 + (tick >> 3)) & 31). Shared with the bank-2 draw twin; reset per
   stage by adv_load (ADV_BSS has room, unlike banked RAM BSS). */
unsigned char fb_tick[MAX_ADV_HAZARDS];

void adv_step_enemies_boss_b5(void) {
    unsigned char i;
    unsigned int cam0 = adv.cam_x, cam1 = adv.cam_y, px0 = adv.px, ex;
    unsigned int py0 = adv.py, ey, ay;

    if (!adv.boss_lock) {
    unsigned int pxr = px0 + PLR_W, pyb = py0 + PLR_H;
    unsigned char tall = (adv.rows > 26);
    /* Enemies: split across even/odd frames (5 per frame) to halve per-frame
       cost. Movement doubles to preserve speed; fire timers decrement by 2
       to preserve rate; headstomp windows (23px) tolerate 2-frame gaps.
       Render stays 60Hz (smooth), player/arrows stay 60Hz (tight). */
    for (i = (unsigned char)(frame_cnt & 1); i < MAX_ADV_ENEMIES; i += 2) {
        unsigned char et = adv.en_type[i];
        if (et == EN_NONE || et == EN_NINJA) continue;
        ex = adv.en_x[i];
        if ((unsigned int)(ex + 24 - cam0) >= 304) continue;
        ey = adv.en_y[i];
        if (tall && (ey < cam1 || ey + 16 >= cam1 + 248)) continue;

        if (et == EN_SLIME || (et == EN_BAT && adv.en_vx[i] != 0)) {
            if (adv.en_vx[i] > 0) {
                ex += 2;
                if (ex >= adv.en_maxx[i]) { ex = adv.en_maxx[i]; adv.en_vx[i] = -1; }
            } else {
                ex -= 2;
                if (ex <= adv.en_minx[i]) { ex = adv.en_minx[i]; adv.en_vx[i] = 1; }
            }
            adv.en_x[i] = ex;
            if (et == EN_BAT && (frame_cnt & 3) == 0) {
                ey += ((frame_cnt & 32) ? 2 : -2);
                adv.en_y[i] = ey;
            }
        } else if (et == EN_BAT) {
            /* Vertical-patrol guide bat: outer split already runs at
               30Hz; move 1px here to preserve speed. */
            if (adv.en_vy[i] >= 0) {
                ey += 1;
                if ((unsigned int)ey >= adv.en_maxx[i]) adv.en_vy[i] = -1;
            } else {
                ey -= 1;
                if ((unsigned int)ey <= adv.en_minx[i]) adv.en_vy[i] = 1;
            }
            adv.en_y[i] = ey;
        } else if (et == EN_RAIJIN) {
            /* Ko-Raijin (Stages 10..12): flies in all 8 directions orbiting above
               the player within its patrol leash and hurls aimed 8-way lightning bolts! */
            ay = (frame_cnt & 64) ? (px0 + 44) : ((px0 > 44) ? (px0 - 44) : 8);
            if (ay < adv.en_minx[i]) ay = adv.en_minx[i];
            if (ay > adv.en_maxx[i]) ay = adv.en_maxx[i];
            if (ex + 3 < ay) ex += 1;
            else if (ex > ay + 3) ex -= 1;
            ay = (py0 > 38) ? (py0 - 26) : 16;
            if (frame_cnt & 32) { if (ay > 34) ay -= 12; }
            else ay += 10;
            if (ay < 30) ay = 30;
            if (ay > ((unsigned int)adv.rows << 3) - 20) ay = ((unsigned int)adv.rows << 3) - 20;
            if (ey + 3 < ay) ey += 1;
            else if (ey > ay + 3) ey -= 1;
            adv.en_x[i] = ex;
            adv.en_y[i] = ey;
            adv.en_vx[i] = (px0 > ex) ? 1 : -1;
            zp_tmp = adv.en_tmr[i];
            if (zp_tmp >= 2) adv.en_tmr[i] = (unsigned char)(zp_tmp - 2);
            else if (zp_tmp == 1) adv.en_tmr[i] = 0;
            if (adv.en_tmr[i] == 0) {
                if (adv_enemy_bolts_full()) {
                    adv.en_tmr[i] = 12;
                } else {
                    adv.en_tmr[i] = 104;
                    adv_fire_arrow(4, ex + 4, ey + 4,
                        adv_aim_8way_to_p1(ex + 4, ey + 4), ARR_BOLT);
                }
            }
        } else if (et == EN_SKEL) {
            /* Hell Shield Skeleton (Stages 7..9): marches with shield raised
               (en_tmr >= 36 blocks frontal arrows), then opens his guard for a
               spear-thrust attack window (en_tmr < 36, vulnerable!). */
            zp_tmp = adv.en_tmr[i];
            zp_tmp = (zp_tmp >= 2) ? (unsigned char)(zp_tmp - 2) : 118;
            adv.en_tmr[i] = zp_tmp;
            if (zp_tmp < 54) {
                /* Shield brace (36..53) then guard OPEN spear-thrust (0..35) */
                adv.en_vx[i] = (px0 > ex) ? 1 : -1;
            } else {
                /* Patrol march with shield up */
                if (adv.en_vx[i] > 0) {
                    if (++ex >= adv.en_maxx[i]) adv.en_vx[i] = -1;
                } else {
                    if (--ex <= adv.en_minx[i]) adv.en_vx[i] = 1;
                }
                adv.en_x[i] = ex;
            }
        } else {
            { unsigned char t = adv.en_tmr[i];
              if (t >= 2) adv.en_tmr[i] = (unsigned char)(t - 2);
              else if (t == 1) adv.en_tmr[i] = 0; }
            if (adv.en_tmr[i] == 0) {
                if (adv_enemy_bolts_full()) {
                    /* Cap in-flight enemy bolts: 8 arrow slots are shared with
                       the player, and a full sky of bolts drags tall stages
                       under the frame budget. Retry shortly instead. */
                    adv.en_tmr[i] = 12;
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
        }

        /* Player headstomp or hurt check */
        if (p_alive[0] &&
            (unsigned int)(pxr - ex) <= (PLR_W + 9) &&
            pyb >= ey && py0 <= ey + 9) {
            if (p_vy[0] > 8 && pyb <= ey + 6) {
                p_vy[0] = -46;
                adv.en_type[i] = EN_NONE;
                adv_spawn_particle(ex, ey, SPR_PUFF_L, 2);
                adv_sfx(SFX_BREAK);
            } else {
                adv_hurt_player(0);
            }
        }
    }

    /* Moving Sawblades (ah_active==HZ_SAW) & rotating firebars (any other
       non-zero type). Firebar packing: ah_minx=center_x, ah_y=center_y,
       ah_vx=tick speed (1/2/4), ah_maxx=start phase 0..31; fixed 24px arm,
       tip ball only.
       Both kinds share one hitbox: hazard top-left in ex, its y+4 in ay
       (mirrors tools/adv_gen/validator.py; table is in fixed PRG3). */
    for (i = 0; i < MAX_ADV_HAZARDS; i++) {
        if (!adv.ah_active[i] || adv.ah_active[i] >= HZ_VSAW) continue;
        /* Firebars stay 60Hz (pixel-exact hitbox edges in the suite + smooth
           rotation); saws split 30Hz below. Tick update here preserves the
           exact tick+=vx per step the suite checks. */
        if (adv.ah_active[i] != HZ_SAW) {
            fb_tick[i] += adv.ah_vx[i];
            if (p_alive[0] && p_invuln[0] == 0 &&
                ABS_DIFF16_LT(px0 + 6, adv.ah_minx[i], 38) &&
                ABS_DIFF16_LT(py0 + 7, adv.ah_y[i], 36)) {
                ey = (unsigned char)((adv.ah_maxx[i] + (fb_tick[i] >> 3)) & 31);
                ex = (unsigned int)((int)adv.ah_minx[i] + fb_off[ey] - 4);
                ay = (unsigned int)((int)adv.ah_y[i] + fb_off[(unsigned char)((ey + 8) & 31)]);
                if ((unsigned int)(px0 + PLR_W - ex) <= (PLR_W + 8) &&
                    ABS_DIFF16_LT(py0 + 7, ay, 10))
                    adv_hurt_player(0);
            }
            continue;
        }
        if (((i ^ frame_cnt) & 1) != 0) continue;
        /* Saws only reach here (firebars continued above at 60Hz). */
        ex = adv.ah_x[i];
        if (adv.ah_vx[i] > 0) {
            ex += 2;
            if (ex >= adv.ah_maxx[i]) { ex = adv.ah_maxx[i]; adv.ah_vx[i] = -1; }
        } else {
            ex -= 2;
            if (ex <= adv.ah_minx[i]) { ex = adv.ah_minx[i]; adv.ah_vx[i] = 1; }
        }
        adv.ah_x[i] = ex;
        ay = adv.ah_y[i] + 4;
        if (p_alive[0] && p_invuln[0] == 0 &&
            (unsigned int)(px0 + PLR_W - ex) <= (PLR_W + 8) &&
            ABS_DIFF16_LT(py0 + 7, ay, 10))
            adv_hurt_player(0);
    }

    /* Pickups (Heart / Shield / Wings / Special Arrows): static, pickup check
       at 30Hz is imperceptible (1-frame delay max). */
    for (i = (unsigned char)(frame_cnt & 1); i < MAX_ADV_PUPS; i += 2) {
        unsigned char pt = adv.ap_type[i];
        if (pt == PUP_NONE || pt == PUP_CRYSTAL) continue;
        ex = adv.ap_x[i];
        if (p_alive[0] &&
            (unsigned int)(px0 + PLR_W - ex) <= (PLR_W + 10) &&
            ABS_DIFF16_LT(py0 + 7, adv.ap_y[i] + 4, 12)) {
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
                if (pt == PUP_DRILL && p_arrtype[0] == ARR_DRILL && p_spec_cnt[0] >= 3) continue;
                if (pt == PUP_BOMB)          p_arrtype[0] = ARR_BOMB;
                else if (pt == PUP_RICOCHET) p_arrtype[0] = ARR_LASER;
                else if (pt == PUP_DRILL)    p_arrtype[0] = ARR_DRILL;
                else if (pt == PUP_BRAMBLE)  p_arrtype[0] = ARR_BRAMBLE;
                else                         p_arrtype[0] = ARR_BOLT;
                p_spec_cnt[0] = 3;
                if (p_ammo[0] < MAX_AMMO) {
                    p_ammo[0] = MAX_AMMO;
                    hud_dirty |= 1;
                }
            }
            if (pt != PUP_DRILL) adv.ap_type[i] = PUP_NONE;
            pup_msg_id = pt;
            pup_msg_p = 0;
            pup_msg_tmr = 120;
            adv_spawn_particle(ex, adv.ap_y[i], SPR_SPARK, 3);
            adv_sfx(SFX_POWERUP);
        }
    }
    } /* !adv.boss_lock */

    /* End Boss AI */
    if (adv.boss_lock && adv.boss_active && adv.boss_hp > 0) {
        unsigned int min_bx = adv.boss_cam_x + 12;
        unsigned int max_bx = adv.boss_cam_x + 196;
        if (adv.boss_inv > 0) adv.boss_inv--;
        adv.boss_dir = (adv.px + 6 < adv.boss_x + 24) ? 1 : 0;

        { unsigned char bt = (unsigned char)BOSS_FAMILY(adv.boss_type);
        if (adv.boss_type >= BOSS_RAIJIN) {
            bank_call_b11(1);
        } else if (adv.boss_type >= BOSS_YUKIONNA) {
            unsigned int band_top = (adv.boss_floor_y >= 176) ? (adv.boss_floor_y - 152) : 32;
            unsigned int band_bot = (adv.boss_floor_y >= 96) ? (adv.boss_floor_y - 64) : 112;
            unsigned char fast = (adv.boss_max_hp >= 12) ? 1 : 0;
            if (adv.boss_type == BOSS_NUREONNA) {
                /* Nure-onna: ghostly sea-serpent emerging from 6 floor/wall/ceiling holes,
                   flying hole-to-hole across the chamber, and sometimes peeking out to throw a fireball! */
                static const unsigned char nure_hx[6] = { 44, 172, 0, 196, 172, 44 };
                static const unsigned char nure_hym[6] = { 0, 1, 2, 2, 0, 1 };
                static const unsigned char nure_hspr[6] = {
                    SPR_BOSS_NURE_FLOOR, SPR_BOSS_NURE_CEIL, SPR_BOSS_NURE_WALL,
                    SPR_BOSS_NURE_WALL,  SPR_BOSS_NURE_FLOOR, SPR_BOSS_NURE_CEIL
                };
                /* Reuse existing locals band_top/band_bot/ex/ey/ay (0 bytes added to ADV_BSS) */
                band_top = adv.cam_y + 24;
                band_bot = (adv.boss_floor_y >= 48) ? (adv.boss_floor_y - 48) : 144;
                ay = (band_top + band_bot) >> 1;
                sp_d = (unsigned char)adv.boss_vx;
                if (sp_d >= 6) sp_d = 0;
                ey = (nure_hym[sp_d] == 0) ? band_bot : ((nure_hym[sp_d] == 1) ? band_top : ay);
                adv.boss_gnd = 0;
                if (adv.boss_phase != 2) {
                    adv.boss_x = adv.boss_cam_x + nure_hx[sp_d];
                    adv.boss_y = ey;
                    orochi_ox = nure_hspr[sp_d];
                    orochi_oy = (unsigned char)(1 | ((sp_d == 2 || (nure_hym[sp_d] != 2 && !adv.boss_dir)) ? OAM_FLIP_H : 0));
                    orochi_tx = 255;
                    if (adv.boss_phase == 3 && adv.boss_tmr == 24) {
                        adv_boss_aim_bolt(ARR_BOLT);
                        adv_spawn_particle(adv.boss_x + 12, adv.boss_y + 12, SPR_SPARK, 0);
                        adv_sfx(SFX_SHOOT);
                    }
                    if (adv.boss_tmr > 0) adv.boss_tmr--;
                    else if (adv.boss_phase == 0) {
                        adv.boss_phase = 1;
                        adv.boss_tmr = 16;
                        adv_spawn_particle(adv.boss_x + 12, adv.boss_y + 12, SPR_PUFF_S, 1);
                        adv_sfx(SFX_OVERTIME);
                    } else if (adv.boss_phase == 1) {
                        if (adv.boss_drop == 1) {
                            adv.boss_phase = 3;
                            adv.boss_tmr = 46;
                        } else {
                            adv.boss_vy = (signed char)((sp_d + 1 >= 6) ? 0 : (sp_d + 1));
                            adv.boss_phase = 2;
                            adv_sfx(SFX_SHOOT);
                        }
                    } else {
                        adv_spawn_particle(adv.boss_x + 12, adv.boss_y + 12, SPR_PUFF_S, 1);
                        adv.boss_vx = (signed char)((sp_d + 1 >= 6) ? 0 : (sp_d + 1));
                        if (++adv.boss_drop >= 3) adv.boss_drop = 0;
                        adv.boss_phase = 0;
                        adv.boss_tmr = 26;
                    }
                } else {
                    /* Flying across chamber from hole sp_d into destination hole sp_k */
                    sp_k = (unsigned char)adv.boss_vy;
                    if (sp_k >= 6) sp_k = 0;
                    ex = adv.boss_cam_x + nure_hx[sp_k];
                    ey = (nure_hym[sp_k] == 0) ? band_bot : ((nure_hym[sp_k] == 1) ? band_top : ay);
                    orochi_tx = nure_hx[sp_k];
                    orochi_ty = (unsigned char)(ey - adv.cam_y);
                    adv.boss_x = adv.boss_cam_x + step_to8((unsigned char)(adv.boss_x - adv.boss_cam_x), nure_hx[sp_k], 3);
                    if (adv.boss_y + 3 < ey) adv.boss_y += 3;
                    else if (adv.boss_y > ey + 3) adv.boss_y -= 3;
                    else adv.boss_y = ey;
                    if (ey > adv.boss_y + 18)      orochi_ox = SPR_BOSS_NURE_DIVE;
                    else if (adv.boss_y > ey + 18) orochi_ox = SPR_BOSS_NURE_RISE;
                    else                           orochi_ox = (frame_cnt & 16) ? SPR_BOSS_NURE_ROAR : SPR_BOSS_NURE_GLIDE;
                    orochi_oy = (unsigned char)(1 | ((ex > adv.boss_x) ? OAM_FLIP_H : 0));
                    if (adv.boss_x == ex && adv.boss_y == ey) {
                        adv_spawn_particle(ex + 12, ey + 12, SPR_PUFF_S, 1);
                        adv_sfx(SFX_CLANG);
                        adv.boss_vx = (signed char)sp_k;
                        if (++adv.boss_drop >= 3) adv.boss_drop = 0;
                        adv.boss_phase = 0;
                        adv.boss_tmr = 26;
                    }
                }
            } else if (adv.boss_type == BOSS_OROCHI_FULL) {
                /* Yamata-no-Orochi: full-screen 8-headed dragon in BG (CHR0 9/10 shimmer).
                   Heads attack ONE AT A TIME (0..7): even heads fire elemental blasts,
                   odd heads extend their green/crimson neck & throat down to bite the player's head! */
                static const unsigned char orochi_hx[8] = { 38, 56, 94, 90, 158, 156, 196, 216 };
                static const unsigned char orochi_hy[8] = { 114, 76, 52, 108, 108, 52, 76, 114 };
                sp_d = (unsigned char)(adv.boss_vx & 7);
                orochi_ox = orochi_hx[sp_d];
                orochi_oy = orochi_hy[sp_d];
                adv.boss_gnd = 1;
                if ((frame_cnt & 31) == 0) set_chr0_b5((frame_cnt & 32) ? 10 : 9);
                if (adv.boss_phase <= 1) {
                    orochi_cx = orochi_ox;
                    orochi_cy = orochi_oy;
                    if (adv.boss_tmr > 0) {
                        if (adv.boss_phase == 1 && !(sp_d & 1) && adv.boss_tmr == 10) {
                            adv_boss_aim_bolt((unsigned char)((sp_d >> 1) & 3));
                            adv_sfx(SFX_SHOOT);
                        }
                        adv.boss_tmr--;
                    } else if (adv.boss_phase == 0) {
                        adv.boss_phase = 1;
                        adv.boss_tmr = 34;
                        adv_sfx(SFX_OVERTIME);
                    } else if (sp_d & 1) {
                        /* Lock onto player's head and swoop neck + jaws down to bite */
                        sp_sx = (unsigned char)(adv.px - adv.boss_cam_x + 6);
                        if (sp_sx < 28) sp_sx = 28;
                        else if (sp_sx > 224) sp_sx = 224;
                        orochi_tx = sp_sx;
                        sp_sy = (unsigned char)adv.py;
                        if (sp_sy < 152) sp_sy = 152;
                        else if (sp_sy > 194) sp_sy = 194;
                        orochi_ty = sp_sy;
                        adv.boss_phase = 2;
                        adv_sfx(SFX_SHOOT);
                    } else {
                        adv.boss_vx = (signed char)((sp_d + 1) & 7);
                        adv.boss_phase = 0;
                        adv.boss_tmr = (adv.boss_hp <= 6) ? 42 : 54;
                    }
                } else if (adv.boss_phase == 2) {
                    /* Lunging neck & open jaws down toward player's head */
                    orochi_cx = step_to8(orochi_cx, orochi_tx, 9);
                    orochi_cy = step_to8(orochi_cy, orochi_ty, 8);
                    if (orochi_cx == orochi_tx && orochi_cy == orochi_ty) {
                        adv.boss_phase = 3;
                        adv.boss_tmr = 22;
                        shake_tmr = 5;
                        adv_spawn_particle(adv.boss_cam_x + orochi_cx - 4, orochi_cy, SPR_SPARK, 3);
                        adv_sfx(SFX_BREAK);
                    }
                } else if (adv.boss_phase == 3) {
                    /* Clamped bite/chomp hold at player's head */
                    if (adv.boss_tmr > 0) adv.boss_tmr--;
                    else adv.boss_phase = 4;
                } else {
                    /* Retracting neck & head back into body */
                    orochi_cx = step_to8(orochi_cx, orochi_ox, 9);
                    orochi_cy = step_to8(orochi_cy, orochi_oy, 8);
                    if (orochi_cx == orochi_ox && orochi_cy == orochi_oy) {
                        adv.boss_vx = (signed char)((sp_d + 1) & 7);
                        adv.boss_phase = 0;
                        adv.boss_tmr = (adv.boss_hp <= 6) ? 42 : 54;
                    }
                }
                adv.boss_x = adv.boss_cam_x + orochi_cx - 12;
                adv.boss_y = (unsigned int)(orochi_cy - 12);
            } else if (adv.boss_type == BOSS_GASHADOKURO) {
                /* Gashadokuro: full-height Kraid-style giant skeleton on right side of screen
                   (CHR0 bank 6=IDLE, bank 7=ROAR). Roars to throw long spiky-tipped femur bones
                   that impale into the left wall so the player can jump on them to shoot its skull. */
                static const unsigned char gasha_tier_y[3] = { 166, 134, 102 };
                adv.boss_x = adv.boss_cam_x + 160;
                adv.boss_y = 48;
                adv.boss_gnd = 1;
                if (adv.boss_vy > 0) {
                    adv.boss_vy--;
                    set_chr0_b5(7); /* Jaw wide open roaring */
                    if (adv.boss_vy == 20) {
                        /* Only throw a femur into an empty tier so stuck femurs last their full 15s;
                           when all 3 tiers are already occupied, spit a bolt from the roaring mouth. */
                        sp_sx = (unsigned char)adv.boss_vx;
                        if (sp_sx >= 3) sp_sx = 0;
                        sp_sy = sp_sx;
                        for (i = 0; i < 3; i++) {
                            if (adv.en_type[sp_sy] == EN_NONE) break;
                            sp_sy++;
                            if (sp_sy >= 3) sp_sy = 0;
                        }
                        if (adv.en_type[sp_sy] == EN_NONE) {
                            adv.en_type[sp_sy] = 1; /* Flying left */
                            adv.en_x[sp_sy] = (140U << 4);
                            adv.en_y[sp_sy] = ((unsigned int)gasha_tier_y[sp_sy] << 4);
                            adv.en_vx[sp_sy] = -40; /* -2.5 px/frame */
                            adv.en_tmr[sp_sy] = 0;
                            adv.en_hp[sp_sy] = 0;
                            sp_sx++;
                            if (sp_sx >= 3) sp_sx = 0;
                            adv.boss_vx = (signed char)sp_sx;
                            adv_sfx(SFX_SHOOT);
                        } else {
                            adv_boss_aim_bolt(ARR_BOLT);
                        }
                    } else if (adv.boss_vy == 0 && adv.boss_inv == 0) {
                        set_chr0_b5(6); /* Return to idle */
                    }
                } else {
                    set_chr0_b5((adv.boss_inv > 0) ? 7 : 6);
                    if (adv.boss_tmr > 0) adv.boss_tmr--;
                    else {
                        adv.boss_vy = 34;
                        adv.boss_tmr = (adv.boss_hp <= 6) ? 44 : 56;
                        shake_tmr = 8;
                        set_chr0_b5(7);
                        adv_sfx(SFX_OVERTIME);
                    }
                }
                /* Step 3 femur slots (en_type: 1=flying left, 2=impaled in left wall as platform) */
                for (i = 0; i < 3; i++) {
                    if (adv.en_type[i] == 1) {
                        sp_nx = (signed int)adv.en_x[i] + (signed int)adv.en_vx[i];
                        if (sp_nx <= (4 << 4)) {
                            adv.en_x[i] = (4U << 4);
                            adv.en_type[i] = 2; /* Stuck into left wall! */
                            adv.en_vx[i] = 0;
                            adv.en_tmr[i] = 135;
                            adv.en_hp[i] = 4; /* 135 + 3*255 = 900 frames = 15.0s platform lifetime */
                            shake_tmr = 4;
                            adv_spawn_particle(adv.boss_cam_x + 8, (adv.en_y[i] >> 4) + 6, SPR_SPARK, 3);
                            adv_sfx(SFX_CLANG);
                        } else {
                            adv.en_x[i] = (unsigned int)sp_nx;
                            sp_sx = (unsigned char)(adv.en_x[i] >> 4);
                            sp_sy = (unsigned char)((adv.en_y[i] >> 4) + 3);
                            if (p_alive[0] &&
                                (unsigned char)(p_px[0] + PLR_W) > (unsigned char)(sp_sx + 2) &&
                                p_px[0] < (unsigned char)(sp_sx + 44) &&
                                (unsigned char)(p_py[0] + PLR_H) > sp_sy &&
                                p_py[0] < (unsigned char)(sp_sy + 10)) {
                                adv_hurt_player(0);
                            }
                        }
                    } else if (adv.en_type[i] == 2) {
                        if (adv.en_tmr[i] > 0) adv.en_tmr[i]--;
                        else if (adv.en_hp[i] > 1) {
                            adv.en_hp[i]--;
                            adv.en_tmr[i] = 255;
                        } else {
                            adv.en_type[i] = EN_NONE;
                            adv_spawn_particle(adv.boss_cam_x + 24, (adv.en_y[i] >> 4) + 6, SPR_PUFF_S, 3);
                        }
                    }
                }
            } else if (adv.boss_type == BOSS_ONI) {
                /* Oni: grounded club-smashing bruiser (48x48). Alternates Club Smash (sends 3-frame
                   jumpable ground shockwave toward player) and Jump-Slam (landing ejects 2
                   projectiles diagonally up-left and up-right). */
                band_bot = adv.boss_floor_y - 48; /* floor_top */
                adv_step_boss_proj(2);
                if (adv.boss_phase == 0) {
                    /* Settle onto arena floor if spawned higher (tall stage), then stalk player */
                    if (adv.boss_y < band_bot) {
                        adv.boss_y += 3;
                        if (adv.boss_y > band_bot) adv.boss_y = band_bot;
                    } else {
                        adv.boss_y = band_bot;
                    }
                    adv.boss_gnd = 1;
                    if (ABS_DIFF16_LT(adv.px + 6, adv.boss_x + 24, 48)) {
                        adv.boss_vx = 0;
                    } else {
                        adv.boss_vx = adv.boss_dir ? -1 : 1;
                        if (adv.boss_vx < 0) {
                            if (adv.boss_x > min_bx) adv.boss_x--;
                        } else {
                            if (adv.boss_x < max_bx) adv.boss_x++;
                        }
                    }
                    if (adv.boss_tmr > 0) adv.boss_tmr--;
                    else {
                        if ((adv.boss_drop & 1) == 0) {
                            /* Club Smash windup */
                            adv.boss_phase = 1;
                            adv.boss_tmr = 20;
                            adv.boss_vx = 0;
                        } else {
                            /* Oni high jump -> landing ejects 2 diagonal rising projectiles */
                            adv.boss_phase = 3;
                            adv.boss_gnd = 0;
                            adv.boss_vy = -6;
                            adv.boss_vx = adv.boss_dir ? -1 : 1;
                            adv.boss_tmr = 0;
                        }
                        adv.boss_drop++;
                    }
                } else if (adv.boss_phase == 1) {
                    /* Club Smash Windup: raise kanabo overhead, then slam & release wave */
                    adv.boss_gnd = 1;
                    if (adv.boss_tmr > 0) adv.boss_tmr--;
                    else {
                        adv.boss_phase = 2;
                        adv.boss_tmr = 22;
                        shake_tmr = 6;
                        adv_sfx(SFX_BOMB);
                        if (adv.boss_x >= adv.boss_cam_x && adv.boss_floor_y >= adv.boss_cam_y + 16) {
                            sp_sx = (unsigned char)(adv.boss_x - adv.boss_cam_x);
                            sp_sx = adv.boss_dir ? ((sp_sx > 8) ? (unsigned char)(sp_sx - 8) : 4)
                                                 : ((sp_sx < 216) ? (unsigned char)(sp_sx + 20) : 224);
                            sp_sy = (unsigned char)(adv.boss_floor_y - adv.boss_cam_y - 16);
                            oni_spawn_proj(sp_sx, sp_sy, adv.boss_dir ? -30 : 30, 0, 1);
                        }
                    }
                } else if (adv.boss_phase == 2) {
                    /* Post-smash / post-landing recovery hold */
                    adv.boss_gnd = 1;
                    if (adv.boss_tmr > 0) adv.boss_tmr--;
                    else {
                        adv.boss_phase = 0;
                        adv.boss_tmr = fast ? 34 : 44;
                    }
                } else {
                    /* Phase 3: Jump & Fall -> landing ejects 2 diagonal rising projectiles L & R */
                    adv.boss_gnd = 0;
                    if (adv.boss_vx < 0) {
                        if (adv.boss_x > min_bx) adv.boss_x--;
                    } else if (adv.boss_vx > 0) {
                        if (adv.boss_x < max_bx) adv.boss_x++;
                    }
                    sp_nx = (signed int)adv.boss_y + (signed int)adv.boss_vy;
                    if (sp_nx < (signed int)band_top) sp_nx = (signed int)band_top;
                    if ((frame_cnt & 3) == 0 && adv.boss_vy < 6) adv.boss_vy++;
                    if (adv.boss_vy > 0 && sp_nx >= (signed int)band_bot) {
                        adv.boss_y = band_bot;
                        adv.boss_gnd = 1;
                        adv.boss_vy = 0;
                        adv.boss_phase = 2;
                        adv.boss_tmr = 16;
                        shake_tmr = 6;
                        adv_sfx(SFX_BREAK);
                        if (adv.boss_x >= adv.boss_cam_x && adv.boss_y >= adv.boss_cam_y) {
                            sp_sx = (unsigned char)(adv.boss_x - adv.boss_cam_x);
                            sp_sy = (unsigned char)(adv.boss_y - adv.boss_cam_y + 22);
                            oni_spawn_proj((unsigned char)(sp_sx + 4), sp_sy, -22, -26, 2);
                            oni_spawn_proj((unsigned char)(sp_sx + 20), sp_sy, 22, -26, 2);
                        }
                    } else {
                        adv.boss_y = (unsigned int)sp_nx;
                    }
                }
            } else {
                /* Tsuchigumo (intelligent web-kiting spider, steered via BANK11 fn=2) &
                   Yuki-Onna (floating ice spirit): share 2D movement in phase 0. */
                sp_k = (adv.boss_type == BOSS_TSUCHIGUMO) ? 1 : 0;
                adv.boss_gnd = 0;
                adv_step_boss_proj(sp_k);
                if (adv.boss_phase == 0) {
                    sp_d = (fast || (frame_cnt & 1) || (sp_k && adv.boss_dir)) ? 2 : 1;
                    if (adv.boss_vx > 0) {
                        adv.boss_x += sp_d;
                        if (adv.boss_x >= max_bx) { adv.boss_x = max_bx; adv.boss_vx = -1; }
                    } else if (adv.boss_vx < 0) {
                        adv.boss_x -= sp_d;
                        if (adv.boss_x <= min_bx) { adv.boss_x = min_bx; adv.boss_vx = 1; }
                    }
                    if ((frame_cnt & 1) == 0 || sp_k) {
                        if (adv.boss_vy > 0) {
                            adv.boss_y++;
                            if (adv.boss_y >= band_bot) adv.boss_vy = -1;
                        } else if (adv.boss_vy < 0) {
                            adv.boss_y--;
                            if (adv.boss_y <= band_top) adv.boss_vy = 1;
                        }
                    }
                    if (adv.boss_tmr > 0) adv.boss_tmr--;
                    else {
                        adv.boss_phase = 1;
                        adv.boss_tmr = sp_k ? 32 : 56;
                    }
                } else if (sp_k) {
                    if (adv.boss_x >= adv.boss_cam_x && adv.boss_y >= adv.boss_cam_y) {
                        sp_sx = (unsigned char)(adv.boss_x - adv.boss_cam_x + 20);
                        sp_sy = (unsigned char)(adv.boss_y - adv.boss_cam_y + 24);
                        if (adv.boss_tmr == 22 || (fast && adv.boss_tmr == 8)) {
                            tsuchi_spawn_volley(sp_sx, sp_sy);
                            adv_sfx(SFX_SHOOT);
                        }
                    }
                    if (adv.boss_tmr > 0) adv.boss_tmr--;
                    else {
                        adv.boss_phase = 0;
                        adv.boss_tmr = fast ? 52 : 70;
                        adv.boss_drop++;
                    }
                } else {
                    sp_d = adv.boss_drop;
                    if (sp_d >= 3) sp_d = 0;
                    if ((frame_cnt & 7) == 0) {
                        if ((frame_cnt & 16) == 0) {
                            if (adv.boss_y > band_top) adv.boss_y--;
                        } else {
                            if (adv.boss_y < band_bot) adv.boss_y++;
                        }
                    }
                    if (adv.boss_x >= adv.boss_cam_x && adv.boss_y >= adv.boss_cam_y) {
                        sp_nx = (signed int)((unsigned int)(unsigned char)(adv.boss_x - adv.boss_cam_x + 12) << 4);
                        sp_ny = (signed int)((unsigned int)(unsigned char)(adv.boss_y - adv.boss_cam_y + 12) << 4);
                        if (sp_d == 0) {
                            if (adv.boss_tmr == 44) {
                                for (sp_d = 0; sp_d < 16; sp_d += 2) yuki_spawn_shard(sp_d);
                                adv_sfx(SFX_CLANG);
                            } else if (fast && adv.boss_tmr == 20) {
                                for (sp_d = 1; sp_d < 16; sp_d += 4) yuki_spawn_shard(sp_d);
                                adv_sfx(SFX_SHOOT);
                            }
                        } else if (sp_d == 1) {
                            if (adv.boss_tmr <= 44 && adv.boss_tmr >= 12 && ((adv.boss_tmr & 3) == 0)) {
                                sp_d = (unsigned char)((44 - adv.boss_tmr) >> 2);
                                yuki_spawn_shard((unsigned char)((sp_d * 2 + (adv.boss_dir ? 0 : 8)) & 15));
                                if (sp_d == 0 || sp_d == 4) adv_sfx(SFX_SHOOT);
                            }
                        } else {
                            if (adv.boss_tmr == 44) {
                                for (sp_d = 8; sp_d <= 16; sp_d += 2) yuki_spawn_shard((unsigned char)(sp_d & 15));
                                adv_sfx(SFX_CLANG);
                            } else if (adv.boss_tmr == 26) {
                                for (sp_d = 9; sp_d < 16; sp_d += 2) yuki_spawn_shard(sp_d);
                                yuki_spawn_shard(4);
                                adv_sfx(SFX_SHOOT);
                            }
                        }
                    }
                    if (adv.boss_tmr > 0) adv.boss_tmr--;
                    else {
                        adv.boss_phase = 0;
                        adv.boss_tmr = fast ? 52 : 68;
                        adv.boss_drop++;
                        if (adv.boss_drop >= 3) adv.boss_drop = 0;
                        adv.boss_vx = (adv.boss_x > adv.boss_cam_x + 112) ? -1 : 1;
                    }
                }
            }
        } else if (bt == BOSS_TENGU) {
            /* Daitengu / Kenshin share Tengu art: airborne boss soaring above
               the arena; Kenshin differs only by load-time HP/palette/opening
               timer, so no extra code here. */
            /* Swooping Daitengu: airborne boss soaring above Dojo platforms */
            if (adv.boss_vx > 0) {
                adv.boss_x += 2;
                if (adv.boss_x >= max_bx) adv.boss_vx = -1;
            } else {
                adv.boss_x -= 2;
                if (adv.boss_x <= min_bx) adv.boss_vx = 1;
            }
            {
                unsigned int band_top = (adv.boss_floor_y >= 184) ? adv.boss_floor_y - 152 : 32;
                unsigned int band_bot = adv.boss_floor_y - 64;
                if ((frame_cnt & 1) == 0) {
                    if (adv.boss_vy > 0) {
                        adv.boss_y++;
                        if (adv.boss_y >= band_bot) adv.boss_vy = -1;
                    } else {
                        adv.boss_y--;
                        if (adv.boss_y <= band_top) adv.boss_vy = 1;
                    }
                }
            }
            if (adv.boss_tmr > 0) adv.boss_tmr--;
            else {
                adv.boss_tmr = 62;
                adv_boss_aim_bolt(ARR_BOLT);
            }
        } else {
            /* Tamamo-no-Mae / Yukimura: 9-tailed fox with nimble running/jumping,
               dedicated 3-phase tail whip melee attack, and blue Kitsunebi fireballs. */
            if (adv.boss_phase == 0) {
                adv.boss_vx = adv.boss_dir ? -2 : 2;
                adv_step_boss_platformer(6);
                if (adv.boss_tmr > 0) adv.boss_tmr--;
                else if (adv.boss_gnd && ABS_DIFF16_LT(adv.px + 6, adv.boss_x + 16, 62)) {
                    adv.boss_phase = 2;
                    adv.boss_vx = 0;
                    adv.boss_tmr = 30;
                } else {
                    adv.boss_phase = 1;
                    if (adv.boss_gnd) { adv.boss_vy = -6; adv.boss_gnd = 0; }
                    adv.boss_vx = adv.boss_dir ? -3 : 3;
                    adv.boss_tmr = 26;
                    adv_boss_aim_bolt(ARR_BOLT);
                }
            } else if (adv.boss_phase == 2) {
                /* Dedicated Tail Whip Attack (from 9-tail-fox-whip.png): grounded raise -> arch -> extended strike */
                adv.boss_vx = 0;
                if (adv.boss_tmr == 12) adv_sfx(SFX_SHOOT);
                if (adv.boss_tmr <= 12 && adv.boss_tmr >= 3 && p_alive[0]) {
                    sp_sx = (unsigned char)(adv.boss_x - adv.boss_cam_x);
                    sp_sx = adv.boss_dir ? ((sp_sx > 24) ? (unsigned char)(sp_sx - 24) : 0)
                                         : (unsigned char)(sp_sx + 28);
                    sp_sy = (unsigned char)(adv.boss_y - adv.boss_cam_y + 10);
                    if ((unsigned char)(p_px[0] + PLR_W - sp_sx) <= (28 + PLR_W) &&
                        (unsigned char)(p_py[0] + PLR_H - sp_sy) <= (18 + PLR_H)) {
                        adv_hurt_player(0);
                    }
                }
                if (adv.boss_tmr > 0) adv.boss_tmr--;
                else {
                    adv.boss_phase = 0;
                    adv.boss_tmr = 34;
                }
            } else {
                signed char prev_vy = adv.boss_vy;
                adv_step_boss_platformer(6);
                if (prev_vy <= 0 && adv.boss_vy > 0) adv_boss_aim_bolt(ARR_BOLT);
                if (adv.boss_tmr > 0) adv.boss_tmr--;
                if (adv.boss_gnd && adv.boss_tmr == 0) {
                    adv.boss_phase = 0;
                    adv.boss_tmr = 36;
                }
            }
        }
        }

        /* Player vs Boss collision (Orochi BG coils, Nure-onna hidden, Otakemaru vortex teleport do 0 damage) */
        if ((adv.boss_type == BOSS_NUREONNA && adv.boss_phase == 0) ||
            (adv.boss_type == BOSS_OTAKEMARU && adv.boss_phase == 2)) {
        } else if (adv.boss_type == BOSS_OROCHI_FULL) {
            if (p_alive[0] && (adv.boss_phase == 3 || (adv.boss_phase == 2 && orochi_cy + 24 >= orochi_ty))) {
                sp_sx = (unsigned char)((unsigned char)(adv.px - adv.boss_cam_x) + 18 - orochi_cx);
                sp_sy = (unsigned char)((unsigned char)adv.py + 18 - orochi_cy);
                if (sp_sx <= 34 && sp_sy <= 34) adv_hurt_player(0);
            }
        } else if (adv.boss_type == BOSS_GASHADOKURO) {
            if (p_alive[0] && adv.px + PLR_W >= adv.boss_cam_x + 156) {
                adv.px = adv.boss_cam_x + 142;
                p_vx[0] = -32;
                adv_hurt_player(0);
            }
        } else if (p_alive[0] &&
            adv.px + PLR_W >= adv.boss_x + 6 && adv.px <= adv.boss_x + 42 &&
            adv.py + PLR_H >= adv.boss_y + 6 && adv.py <= adv.boss_y + 44) {
            if (p_vy[0] > 8 && adv.py + PLR_H <= adv.boss_y + 14 && adv.boss_inv == 0 &&
                !(adv.boss_type == BOSS_KAMAITACHI && adv.boss_phase == 2 && adv.boss_tmr <= 32)) {
                p_vy[0] = -48;
                if (adv.boss_hp > 1) adv.boss_hp--;
                else adv.boss_hp = 0;
                adv.boss_inv = 24;
                hud_dirty |= 2;
                shake_tmr = 6;
                adv_spawn_particle(adv.boss_x + 20, adv.boss_y + 6, SPR_SPARK, 3);
                if (adv.boss_hp == 0) {
                    adv.boss_active = 0;
                    adv.clear = 1;
                    if (adv.boss_type >= BOSS_YUKIONNA) {
                        for (i = 0; i < MAX_ADV_ENEMIES; i++) adv.en_type[i] = EN_NONE;
                    }
                    puff_x[1] = (unsigned char)(adv.boss_x - adv.cam_x + 24);
                    puff_y[1] = (unsigned char)(adv.boss_y - adv.cam_y + 24);
                    puff_pal[1] = 0;
                    puff_tmr[1] = PUFF_BOSS_FRAMES;
                    adv_sfx(SFX_WIN);
                } else {
                    adv_sfx(SFX_BREAK);
                }
            } else {
                adv_hurt_player(0);
            }
        }
    }
}
