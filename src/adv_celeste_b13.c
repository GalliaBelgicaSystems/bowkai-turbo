/* BANK13: Celeste / Super Meat Boy / Mario Multiverse Adventure Mechanics Engine
   - Crumble / Falling Blocks (MAX_CRUMBLE=8: TILE_CRUMBLE -> TILE_CRUMBLE_SHK -> EMPTY -> respawn)
   - Bounce Springs + Sideways Wall Bumpers (TILE_SPRING 0x0F: top launch or airborne diagonal pinball)
   - Slippery Ice Floors (TILE_ICE 0x0E: sets adv_on_ice flag for BANK1 physics)
   - Shootable Target Switch (TILE_TARGET 0x8C, MAX_SW_GATES=16):
       * Timed Gate mode (only 'D' blocks): opens all gates for 4s
       * Mario Multiverse ON/OFF Toggle mode ('D' + 'd' blocks): flips all A<->B blocks on each arrow hit!
   - Vertical Saws (HZ_VSAW=3) & Extra Hazard Slots #4..#7 (ah2_*, cap=8)
   - Moving Track Platforms (HZ_PLAT=4 horiz, HZ_VPLAT=5 vert: 24px wide rideable girders)
   - Falling Icicles (TILE_ICICLE_DN 0x1F, MAX_ICICLES=5: shake -> detach -> fall -> shatter -> respawn)
   - Respawning Dash Crystals (PUP_CRYSTAL=10: resets dash_cd + airjump, respawns in 2.5s)
   - 3rd Checkpoint Flagpole (adv_chk3_x/y/hit) for extra-long stages */
#include "game.h"
#include "sfx.h"

extern unsigned char __fastcall__ fast_b13_tile_at(unsigned char row);
extern unsigned char __fastcall__ fast_b13_plr_tiles(void);
extern unsigned char __fastcall__ fast_b13_step_ent(void);
extern void __fastcall__ fast_b13_step_plats(void);
extern unsigned char __fastcall__ fast_b13_step_icicles(void);
extern void __fastcall__ fast_b13_oam(void);
extern unsigned char __fastcall__ fast_b13_find_tile(unsigned char row);

#define MAX_CRUMBLE   8
#define MAX_SW_GATES 16
#define MAX_ICICLES   5

#define B13_TILES  0x01
#define B13_VSAW   0x02
#define B13_EX_HZ  0x04
#define B13_CRYS   0x08
#define B13_CHK3   0x10
#define B13_NINJA  0x20
#define B13_PLAT   0x40
#define B13_ICICLE 0x80

/* sw_flags bits */
#define SWF_HAS_B  0x01
#define SWF_STATE  0x02
#define SWF_PEND   0x04

unsigned char adv_on_ice;
unsigned char adv_b13_mask;
unsigned char ah2_active[MAX_ADV_HAZARDS_EX];
unsigned int  ah2_x[MAX_ADV_HAZARDS_EX];
unsigned int  ah2_y[MAX_ADV_HAZARDS_EX];
signed char   ah2_vx[MAX_ADV_HAZARDS_EX];
unsigned int  ah2_minx[MAX_ADV_HAZARDS_EX];
unsigned int  ah2_maxx[MAX_ADV_HAZARDS_EX];
unsigned char fb_tick2[MAX_ADV_HAZARDS_EX];
unsigned int  adv_chk3_x;
unsigned int  adv_chk3_y;
unsigned char adv_chk3_hit;
unsigned char crys_tmr[MAX_ADV_PUPS];

static unsigned char crm_c[MAX_CRUMBLE];
static unsigned char crm_r[MAX_CRUMBLE];
static unsigned char crm_tmr[MAX_CRUMBLE];
static unsigned char crm_act;

static unsigned char sw_tmr;
static unsigned char sw_cnt;
static unsigned char sw_c[MAX_SW_GATES];
static unsigned char sw_r[MAX_SW_GATES]; /* bit 7 = kind (0:'D', 1:'d'), bits 0..6 = row */
static unsigned char sw_flags;
static unsigned char sw_q_idx;

unsigned char ic_cnt;
unsigned char ic_c[MAX_ICICLES];
unsigned char ic_r[MAX_ICICLES];
unsigned char ic_dy[MAX_ICICLES];
unsigned char ic_st[MAX_ICICLES]; /* bits 6..7 = state (0..3), bits 0..5 = timer */

static unsigned char b13_spr_cd;

static unsigned char b13_clip_sx(unsigned int wx) {
    unsigned int d = wx - adv.cam_x;
    return (d > 248U) ? 255 : (unsigned char)d;
}

static unsigned char b13_clip_sy(unsigned int wy) {
    unsigned int d = wy - adv.cam_y;
    return (d >= 232U) ? 255 : (unsigned char)d;
}

static void b13_spawn_pt(unsigned int wx, unsigned int wy, unsigned char tile, unsigned char pal) {
    unsigned char pi;
    for (pi = 0; pi < MAX_PARTICLES; pi++) {
        if (pt_tmr[pi] == 0) {
            pt_tmr[pi] = 12;
            adv_pwx[pi] = wx;
            adv_pwy[pi] = wy;
            pt_x[pi] = b13_clip_sx(wx);
            pt_y[pi] = b13_clip_sy(wy);
            pt_tile[pi] = tile;
            pt_pal[pi] = pal;
            return;
        }
    }
}

static unsigned int b13_row_off(unsigned char r) {
    if (adv.rows <= 26) return (unsigned int)r << 8;
    if (adv.cols > 96)  return (unsigned int)r << 7;
    if (adv.cols > 64)  return ((unsigned int)r << 6) + ((unsigned int)r << 5);
    return (unsigned int)r << 6;
}

static void b13_queue_tile(unsigned char cc, unsigned char cr, unsigned char tile) {
    arena_map[b13_row_off(cr) + cc] = tile;
    if (adv.crack_q_cnt < 8) {
        adv.crack_q_c[adv.crack_q_cnt] = cc;
        adv.crack_q_r[adv.crack_q_cnt] = cr;
        adv.crack_q_cnt++;
    }
}

static void b13_trigger_crumble(unsigned char cc, unsigned char cr) {
    unsigned char i, free_i = 255;
    for (i = 0; i < MAX_CRUMBLE; i++) {
        if (crm_tmr[i] != 0 && crm_c[i] == cc && crm_r[i] == cr) return;
        if (crm_tmr[i] == 0 && free_i == 255) free_i = i;
    }
    if (free_i == 255) return;
    crm_c[free_i] = cc;
    crm_r[free_i] = cr;
    crm_tmr[free_i] = 24;
    crm_act++;
    b13_queue_tile(cc, cr, (adv_custom_chr & 2) ? TILE_WOOD : (adv_custom_chr ? 0x69 : TILE_CRUMBLE_SHK));
}

/* Apply Mario Multiverse ON/OFF toggle state to arena_map and schedule chunked VRAM flush */
static void b13_apply_onoff(void) {
    unsigned char i, want, rr, st = (sw_flags & SWF_STATE) ? 1 : 0;
    unsigned int px0 = adv.px, py0 = adv.py, u1, u2;
    for (i = 0; i < sw_cnt; i++) {
        rr = (unsigned char)(sw_r[i] & 0x7F);
        want = ((((sw_r[i] & 0x80) ? 1 : 0) ^ st) == 0) ? TILE_GATE : TILE_GATE_OPEN;
        if (want == TILE_GATE) {
            u1 = (unsigned int)sw_c[i] << 3;
            u2 = ARENA_Y_TOP + ((unsigned int)rr << 3);
            if (px0 + PLR_W > u1 && px0 < u1 + 8 &&
                py0 + PLR_H > u2 && py0 < u2 + 8) {
                sw_flags |= SWF_PEND;
                return;
            }
        }
    }
    sw_flags &= (unsigned char)(~SWF_PEND);
    for (i = 0; i < sw_cnt; i++) {
        rr = (unsigned char)(sw_r[i] & 0x7F);
        want = ((((sw_r[i] & 0x80) ? 1 : 0) ^ st) == 0) ? TILE_GATE : TILE_GATE_OPEN;
        arena_map[b13_row_off(rr) + sw_c[i]] = want;
    }
    sw_q_idx = 0;
}

/* fn = 0: Stage load init (PPU off) — scan Celeste/Multiverse tiles & entities. */
static void adv_celeste_init_b13(void) {
    unsigned char c, mask = adv_custom_chr ? (unsigned char)(adv_b13_mask & (B13_TILES | B13_ICICLE)) : 0;
    adv_on_ice = 0;
    sw_tmr = 0;
    sw_cnt = 0;
    sw_flags = 0;
    sw_q_idx = 255;
    crm_act = 0;
    ic_cnt = 0;
    b13_spr_cd = 0;
    adv_chk3_hit = 0;
    for (c = 0; c < MAX_CRUMBLE; c++) crm_tmr[c] = 0;
    for (c = 0; c < MAX_ADV_PUPS; c++) {
        crys_tmr[c] = 0;
        if (adv.ap_type[c] == PUP_CRYSTAL) mask |= B13_CRYS;
    }
    for (c = 0; c < MAX_ADV_HAZARDS; c++) {
        if (adv.ah_active[c] >= HZ_PLAT) mask |= B13_PLAT;
        else if (adv.ah_active[c])       mask |= B13_VSAW;
    }
    for (c = 0; c < MAX_ADV_HAZARDS_EX; c++) {
        fb_tick2[c] = 0;
        if (ah2_active[c] >= HZ_PLAT) mask |= B13_PLAT;
        else if (ah2_active[c])       mask |= B13_EX_HZ;
    }
    for (c = 0; c < MAX_ADV_ENEMIES; c++) {
        if (adv.en_type[c] == EN_NINJA) { mask |= B13_NINJA; break; }
    }
    if (adv_chk3_x) mask |= B13_CHK3;
    if (!adv_custom_chr || (mask & B13_ICICLE)) {
        unsigned char rows = adv.rows, rr, fc;
        zp_st = adv_custom_chr ? 0x8C : 0;
        mask &= (unsigned char)(~B13_ICICLE);
        for (rr = 0; rr < rows; rr++) {
            zp_sx = 0;
            for (;;) {
                fc = fast_b13_find_tile(rr);
                if (fc == 255) break;
                if (zp_sa == 0x8C || zp_sa == TILE_ICICLE_DN) {
                    if (ic_cnt < MAX_ICICLES) {
                        ic_c[ic_cnt] = fc;
                        ic_r[ic_cnt] = rr;
                        ic_dy[ic_cnt] = 0;
                        ic_st[ic_cnt] = 0;
                        ic_cnt++;
                        mask |= B13_ICICLE;
                    }
                    if (adv_custom_chr && ic_cnt >= MAX_ICICLES) break;
                } else if (zp_sa == TILE_GATE || zp_sa == TILE_GATE_OPEN) {
                    mask |= B13_TILES;
                    if (zp_sa == TILE_GATE_OPEN) sw_flags |= SWF_HAS_B;
                    if (sw_cnt < MAX_SW_GATES) {
                        sw_c[sw_cnt] = fc;
                        sw_r[sw_cnt] = (zp_sa == TILE_GATE_OPEN) ? (unsigned char)(rr | 0x80) : rr;
                        sw_cnt++;
                    }
                } else {
                    mask |= B13_TILES;
                }
                if (fc >= 254) break;
                zp_sx = (unsigned char)(fc + 1);
            }
            if (adv_custom_chr && ic_cnt >= MAX_ICICLES) break;
        }
    }
    adv_b13_mask = mask;
}

/* fn = 2: Arrow struck TILE_TARGET ('G')! */
static void adv_celeste_switch_b13(void) {
    unsigned char i;
    if (sw_flags & SWF_HAS_B) {
        /* Mario Multiverse ON/OFF mode (uses sw_tmr as 12-frame debounce) */
        if (sw_tmr > 0) return;
        sw_tmr = 12;
        sw_flags ^= SWF_STATE;
        b13_apply_onoff();
        b13_spawn_pt(adv.px + 4, adv.py, SPR_SPARK, 3);
        bank_sfx(SFX_POWERUP);
        return;
    }
    /* Classic timed gate mode: open all 'D' gates for 4 seconds */
    sw_tmr = 240;
    for (i = 0; i < sw_cnt; i++) {
        unsigned char rr = (unsigned char)(sw_r[i] & 0x7F);
        if (arena_map[b13_row_off(rr) + sw_c[i]] == TILE_GATE) {
            arena_map[b13_row_off(rr) + sw_c[i]] = TILE_GATE_OPEN;
        }
    }
    sw_q_idx = 0;
    b13_spawn_pt(adv.px + 4, adv.py, SPR_SPARK, 3);
    bank_sfx(SFX_POWERUP);
}

/* fn = 1: Per-frame tick (called from adv_step_b1 when !adv.boss_lock). */
static void adv_celeste_step_b13(void) {
    unsigned char i, t, m;
    unsigned int px0, py0, u1, u2;
    if (adv.boss_lock) return;
    m = adv_b13_mask;
    if (b13_spr_cd > 0) b13_spr_cd--;

    /* ON/OFF crush-safe pending flip + chunked VRAM queue flush (max 6 tiles/frame) */
    if (sw_flags & SWF_PEND) b13_apply_onoff();
    if (sw_q_idx < sw_cnt) {
        unsigned char fl = 0;
        while (sw_q_idx < sw_cnt && adv.crack_q_cnt < 8 && fl < 6) {
            adv.crack_q_c[adv.crack_q_cnt] = sw_c[sw_q_idx];
            adv.crack_q_r[adv.crack_q_cnt] = (unsigned char)(sw_r[sw_q_idx] & 0x7F);
            adv.crack_q_cnt++;
            sw_q_idx++;
            fl++;
        }
        if (sw_q_idx >= sw_cnt) sw_q_idx = 255;
    }

    /* 1..3. Slippery Ice, Bounce Springs + Side Bumpers, Crumble Blocks */
    if (m & B13_TILES) {
        t = fast_b13_plr_tiles();
        if (t & 1) {
            p_vy[0] = -76;
            p_ground[0] = 0;
            p_coyote[0] = 0;
            p_dash[0] = 0;
            p_dash_cd[0] = 0;
            p_airjump[0] = 1;
            b13_spr_cd = 6;
            b13_spawn_pt(adv.px + 2, adv.py + 10, SPR_SPARK, 3);
            bank_sfx(SFX_JUMP);
        } else if (!p_ground[0] && b13_spr_cd == 0 && p_alive[0] && adv.py >= ARENA_Y_TOP) {
            unsigned char mr = (unsigned char)((adv.py + 6 - ARENA_Y_TOP) >> 3);
            if (mr < adv.rows) {
                unsigned int ro = b13_row_off(mr);
                unsigned char lc = (adv.px >= 1) ? (unsigned char)((adv.px - 1) >> 3) : 0;
                unsigned char rc = (unsigned char)((adv.px + PLR_W) >> 3);
                if (lc < adv.cols && arena_map[ro + lc] == TILE_SPRING) {
                    p_vy[0] = -68; p_vx[0] = 42; p_facing[0] = 0;
                    p_dash[0] = 0; p_dash_cd[0] = 0; p_airjump[0] = 1;
                    b13_spr_cd = 8;
                    b13_spawn_pt(adv.px, adv.py + 6, SPR_SPARK, 3);
                    bank_sfx(SFX_JUMP);
                } else if (rc < adv.cols && arena_map[ro + rc] == TILE_SPRING) {
                    p_vy[0] = -68; p_vx[0] = -42; p_facing[0] = 1;
                    p_dash[0] = 0; p_dash_cd[0] = 0; p_airjump[0] = 1;
                    b13_spr_cd = 8;
                    b13_spawn_pt(adv.px + PLR_W, adv.py + 6, SPR_SPARK, 3);
                    bank_sfx(SFX_JUMP);
                }
            }
        }
        if (t & 2) b13_trigger_crumble(zp_sx, zp_sy);
        if (t & 4) b13_trigger_crumble(zp_st, zp_sa);

        if (crm_act) {
            px0 = adv.px;
            py0 = adv.py;
            for (i = 0; i < MAX_CRUMBLE; i++) {
                t = crm_tmr[i];
                if (t == 0) continue;
                if (t <= 24) {
                    if (t == 1) {
                        b13_queue_tile(crm_c[i], crm_r[i], TILE_EMPTY);
                        b13_spawn_pt((unsigned int)crm_c[i] << 3,
                                     ARENA_Y_TOP + ((unsigned int)crm_r[i] << 3), SPR_PUFF_S, 1);
                        bank_sfx(SFX_BREAK);
                        crm_tmr[i] = 175;
                    } else {
                        crm_tmr[i] = (unsigned char)(t - 1);
                    }
                } else if (t == 25) {
                    u1 = (unsigned int)crm_c[i] << 3;
                    u2 = ARENA_Y_TOP + ((unsigned int)crm_r[i] << 3);
                    if (px0 + PLR_W <= u1 || px0 >= u1 + 8 ||
                        py0 + PLR_H <= u2 || py0 >= u2 + 8) {
                        b13_queue_tile(crm_c[i], crm_r[i], TILE_CRUMBLE);
                        crm_tmr[i] = 0;
                        if (crm_act) crm_act--;
                    }
                } else {
                    crm_tmr[i] = (unsigned char)(t - 1);
                }
            }
        }
    }

    /* 4. Target Switch timer (debounce in ON/OFF mode; 4s re-close in classic gate mode) */
    if (sw_tmr > 0) {
        sw_tmr--;
        if (!(sw_flags & SWF_HAS_B) && sw_tmr == 0 && sw_cnt > 0) {
            px0 = adv.px;
            py0 = adv.py;
            t = 0;
            for (i = 0; i < sw_cnt; i++) {
                u1 = (unsigned int)sw_c[i] << 3;
                u2 = ARENA_Y_TOP + ((unsigned int)(sw_r[i] & 0x7F) << 3);
                if (px0 + PLR_W > u1 && px0 < u1 + 8 &&
                    py0 + PLR_H > u2 && py0 < u2 + 8) {
                    t = 1;
                    break;
                }
            }
            if (t) {
                sw_tmr = 6;
            } else {
                for (i = 0; i < sw_cnt; i++) {
                    arena_map[b13_row_off((unsigned char)(sw_r[i] & 0x7F)) + sw_c[i]] = TILE_GATE;
                }
                sw_q_idx = 0;
                bank_sfx(SFX_CLANG);
            }
        }
    }

    /* 5. Moving Track Platforms (HZ_PLAT=4, HZ_VPLAT=5 in slots 0..7, ASM ~150 cyc/plat!) */
    if (m & B13_PLAT) fast_b13_step_plats();

    /* 6. Falling Icicles (ASM ~280 cyc total; C handles rare state transitions only) */
    if (m & B13_ICICLE) {
        t = fast_b13_step_icicles();
        if (t) {
            if (t & 0x80) bank_hurt_player(0);
            for (i = 0; i < ic_cnt; i++) {
                if (t & (unsigned char)(1 << i)) {
                    unsigned char st = (unsigned char)(ic_st[i] >> 6);
                    if (st == 2) {
                        b13_queue_tile(ic_c[i], ic_r[i], TILE_EMPTY);
                        bank_sfx(SFX_SHOOT);
                    } else if (st == 3) {
                        b13_spawn_pt((unsigned int)ic_c[i] << 3,
                                     ARENA_Y_TOP + ((unsigned int)ic_r[i] << 3) + ic_dy[i],
                                     SPR_PUFF_S, 3);
                        if (!(t & 0x80)) bank_sfx(SFX_BREAK);
                    } else if (st == 0) {
                        b13_queue_tile(ic_c[i], ic_r[i], adv_custom_chr ? 0x8C : TILE_ICICLE_DN);
                    }
                }
            }
        }
    }

    /* 7..10. Vertical Saws, Extra Hazards, Dash Crystals, Checkpoints (~300 cycles in ASM!) */
    t = fast_b13_step_ent();
    if (!t) return;

    if (t & 0x01) bank_hurt_player(0);
    if (t & 0x02) {
        i = zp_st;
        b13_spawn_pt(adv.ap_x[i], adv.ap_y[i], SPR_SPARK, 3);
    }
    if (t & 0x04) {
        i = zp_sa;
        p_dash_cd[0] = 0;
        p_airjump[0] = 1;
        crys_tmr[i] = 150;
        b13_spawn_pt(adv.ap_x[i], adv.ap_y[i], SPR_CATCH2, 3);
        bank_sfx(SFX_CATCH);
    }
    if (t & 0x38) {
        if (t & 0x08) {
            adv.chk_hit |= 1;
            u1 = adv.chk_x; u2 = adv.chk_y;
        }
        if (t & 0x10) {
            adv.chk_hit |= 2;
            u1 = adv.chk2_x; u2 = adv.chk2_y;
        }
        if (t & 0x20) {
            adv_chk3_hit = 1;
            u1 = adv_chk3_x; u2 = adv_chk3_y;
        }
        adv.chk_anim = adv_custom_chr ? 32 : 14;
        adv_cp_active = 1;
        adv_cp_stage = adv.stage;
        adv_cp_zone = adv.zone;
        adv_cp_x = u1;
        adv_cp_y = u2;
        adv.safe_x = u1;
        adv.safe_y = u2;
        b13_spawn_pt(u1 + 4, u2 - 6, SPR_SPARK, 3);
        b13_spawn_pt(u1 + 4, u2 + 2, SPR_SPARK, 0);
        bank_sfx(SFX_POWERUP);
    }
}

static const unsigned char b13_vtx_tiles[16] = {
    0xEC, 0xED, 0xEE, 0xEF,
    0xED, 0xEC, 0xEF, 0xEE,
    0xEF, 0xEE, 0xED, 0xEC,
    0xEE, 0xEF, 0xEC, 0xED
};
static const unsigned char b13_vtx_attr[4] = {
    1, 1 | OAM_FLIP_H, 1 | OAM_FLIP_H | OAM_FLIP_V, 1 | OAM_FLIP_V
};

static void adv_portal_oam_b13(void) {
    unsigned char sx, sy, ph, at, ti, k;
    if (!adv.has_portal || !(adv_custom_chr & 2) || !adv.boss_x || adv.rows > 26) return;
    if (spr_idx > 236) return;
    if (adv.boss_x + 16 <= adv.cam_x || adv.boss_x >= adv.cam_x + 256) return;
    sx = (unsigned char)(adv.boss_x - adv.cam_x);
    sy = (unsigned char)(adv.boss_y - 1);
    ph = (unsigned char)((frame_cnt >> 3) & 3);
    at = b13_vtx_attr[ph];
    ti = (unsigned char)(ph << 2);
    for (k = 0; k < 4; k++) {
        OAM_BUF[spr_idx + 0] = (k & 2) ? (unsigned char)(sy + 8) : sy;
        OAM_BUF[spr_idx + 1] = b13_vtx_tiles[ti + k];
        OAM_BUF[spr_idx + 2] = at;
        OAM_BUF[spr_idx + 3] = (k & 1) ? (unsigned char)(sx + 8) : sx;
        spr_idx = (unsigned char)(spr_idx + 4);
    }
}

void __fastcall__ adv_b13_dispatch(unsigned char fn) {
    if (fn == 0)      adv_celeste_init_b13();
    else if (fn == 1) adv_celeste_step_b13();
    else if (fn == 2) adv_celeste_switch_b13();
    else {
        if (adv_b13_mask & 0x1E) fast_b13_oam();
        adv_portal_oam_b13();
    }
}
