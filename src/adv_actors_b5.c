/* BANK5: Adventure actors — enemies, moving hazards, pickups and the end-boss
   AI. Split out of src/adventure.c (BANK1) because the world-Y (16-bit)
   conversion pushed a single 16K bank over budget.

   Cross-bank calls go through the small wrappers below: particle spawning is
   duplicated because it only touches WRAM/ZP, while player damage, arrow
   spawning and SFX live elsewhere and are reached by switching banks and
   switching back to BANK5. Tall collision needs no switch (it is in this
   bank); flat collision is the BANK1 asm fast path. */
#include "game.h"
#include "sfx.h"

/* Rotating-firebar tick counters (uchar, wraps every 256 frames; phase =
   (phase0 + (tick >> 3)) & 31). Shared with the bank-2 draw twin; reset per
   stage by adv_load (ADV_BSS has room, unlike banked RAM BSS). */
unsigned char fb_tick[MAX_ADV_HAZARDS];

static unsigned char b5_clip_sx(unsigned int wx, unsigned int camx) {
    if (wx < camx) return 255;
    if (wx - camx > 255) return 255;
    return (unsigned char)(wx - camx);
}
static unsigned char b5_clip_sy(unsigned int wy, unsigned int camy) {
    if (wy < camy) return 255;
    if (wy - camy >= 240) return 255;
    return (unsigned char)(wy - camy);
}

static void adv_spawn_particle(unsigned int wx, unsigned int wy, unsigned char tile, unsigned char pal) {
    unsigned char i;
    for (i = 0; i < MAX_PARTICLES; i++) {
        if (pt_tmr[i] == 0) {
            pt_tmr[i] = 12;
            adv_pwx[i] = wx;
            adv_pwy[i] = wy;
            pt_x[i] = b5_clip_sx(wx, adv.cam_x);
            pt_y[i] = b5_clip_sy(wy, adv.cam_y);
            pt_tile[i] = tile;
            pt_pal[i] = pal;
            return;
        }
    }
}

/* Tall collision lives in this bank (direct call); flat collision lives in
   BANK1 (crt0.s BANK1 segment), so it must go through the fixed-bank
   wrapper which maps BANK1 and restores BANK5. Calling fast_adv_col
   directly while BANK5 is mapped executes garbage and resets the machine. */
#define adv_col_at(wx, wy) ((adv.rows > 26) ? (zp_sy = (unsigned char)(wy), zp_st = (unsigned char)((unsigned int)(wy) >> 8), fast_adv_col_tall((unsigned int)(wx))) : bank_adv_col(5, (unsigned int)(wx), (unsigned int)(wy), 0))

#define adv_hurt_player(is_pit) bank_hurt_player(5, (is_pit))
#define adv_fire_arrow(owner, wx, wy, dir, kind) bank_fire_arrow(5, (owner), (wx), (wy), (dir), (kind))
#define adv_sfx(id) bank_sfx(5, (id))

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

/* Shared terrain-aware platformer physics (walls, gravity, jumps, one-way drops) for on-foot bosses */
static void adv_step_boss_platformer(unsigned char jump_vy) {
    unsigned int min_bx = adv.boss_cam_x + 8;
    unsigned int max_bx = adv.boss_cam_x + 216;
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
    if (ny > (signed int)adv.rows * 8 - 16) ny = (signed int)adv.rows * 8 - 16;
    adv.boss_y = (unsigned int)ny;
    adv.boss_gnd = 0;

    xl = adv.boss_x + 4;
    xr = adv.boss_x + 26;
    if (adv.boss_vy < 0) {
        if (adv_col_at(xl, adv.boss_y + 2) >= COL_SOLID ||
            adv_col_at(xr, adv.boss_y + 2) >= COL_SOLID) {
            adv.boss_y = ((((adv.boss_y + 2 - ARENA_Y_TOP) & 0xFFF8U) + ARENA_Y_TOP) + 6);
            adv.boss_vy = 0;
        }
    } else {
        bot = adv.boss_y + 32;
        c1 = adv_col_at(xl, bot);
        c2 = adv_col_at(xr, bot);
        hit = (c1 >= COL_SOLID || c2 >= COL_SOLID);
        if (!hit && adv.boss_drop == 0 && (c1 == COL_ONEWAY || c2 == COL_ONEWAY)) {
            unsigned int ptop = (((bot - ARENA_Y_TOP) & 0xFFF8U) + ARENA_Y_TOP + 4);
            if (old_bot <= ptop) hit = 1;
        }
        if (hit) {
            adv.boss_y = ((((bot - ARENA_Y_TOP) & 0xFFF8U) + ARENA_Y_TOP) - 32);
            adv.boss_vy = 0;
            adv.boss_gnd = 1;
        }
    }

    /* Grounded boss seeks player vertically across arena platforms */
    if (adv.boss_gnd && p_alive[0]) {
        if (adv.py > adv.boss_y + 28 && (frame_cnt & 15) == 0 && adv_col_at(adv.boss_x + 16, adv.boss_y + 33) == COL_ONEWAY) {
            adv.boss_drop = 12;
            adv.boss_gnd = 0;
        } else if (adv.py + 18 < adv.boss_y + 16 && (adv.boss_tmr == 18 || adv.boss_tmr == 34)) {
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
    /* Enemies */
    for (i = 0; i < MAX_ADV_ENEMIES; i++) {
        unsigned char et = adv.en_type[i];
        if (et == EN_NONE) continue;
        ex = adv.en_x[i];
        if ((unsigned int)(ex + 24 - cam0) >= 304) continue;
        ey = adv.en_y[i];
        if (cam1 && (ey < cam1 || ey + 16 >= cam1 + 248)) continue;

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
                adv_sfx(SFX_BREAK);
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
            ay = (unsigned int)((int)adv.ah_y[i] + fb_off[(unsigned char)((ey + 8) & 31)]);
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
            adv_sfx(SFX_POWERUP);
        }
    }
    } /* !adv.boss_lock */

    /* End Boss AI */
    if (adv.boss_lock && adv.boss_active && adv.boss_hp > 0) {
        unsigned int min_bx = adv.boss_cam_x + 12;
        unsigned int max_bx = adv.boss_cam_x + 212;
        if (adv.boss_inv > 0) adv.boss_inv--;
        adv.boss_dir = (adv.px + 6 < adv.boss_x + 16) ? 1 : 0;

        { unsigned char bt = (unsigned char)(adv.boss_type & 3);
        if (bt == BOSS_TENGU) {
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
                unsigned int band_top = (adv.boss_floor_y >= 184) ? adv.boss_floor_y - 144 : 40;
                unsigned int band_bot = adv.boss_floor_y - 48;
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
            /* Tamamo-no-Mae / Yukimura share Tamamo art: duelists with fast
               leaps, dashes & mid-air 8-way shots; Yukimura differs only by
               load-time HP/palette/opening timer. */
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
        }

        /* Player vs Boss collision (headstomp deals 1 damage; body hit hurts player) */
        if (p_alive[0] &&
            adv.px + PLR_W >= adv.boss_x + 2 && adv.px <= adv.boss_x + 28 &&
            adv.py + PLR_H >= adv.boss_y + 2 && adv.py <= adv.boss_y + 30) {
            if (p_vy[0] > 8 && adv.py + PLR_H <= adv.boss_y + 10 && adv.boss_inv == 0) {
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
