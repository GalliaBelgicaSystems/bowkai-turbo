/* BANK13: Celeste / Super Meat Boy Adventure Mechanics Engine
   - Crumble / Falling Blocks (TILE_CRUMBLE 0x0D -> TILE_CRUMBLE_SHK 0x8F -> TILE_EMPTY -> respawn)
   - Bounce Springs (TILE_SPRING 0x0F: high launch + dash/airjump refresh)
   - Slippery Ice Floors (TILE_ICE 0x0E: sets adv_on_ice flag for BANK1 physics)
   - Shootable Target Switch (TILE_TARGET 0x8C) -> Timed Switch Gates (TILE_GATE 0x8D <-> TILE_GATE_OPEN 0x8E)
   - Vertical Saws (HZ_VSAW = 3) & Extra Hazard Slots #4..#7 (ah2_*, raising cap 4 -> 8)
   - Respawning Dash Crystals (PUP_CRYSTAL = 10: resets dash_cd + airjump, respawns in 2.5s)
   - 3rd Checkpoint Flagpole (adv_chk3_x/y/hit) for extra-long stages

   Uses static/ZP scratch + BANK13 ASM helpers (fast_b13_tile_at, fast_b13_oam)
   for zero C-stack overhead on the hot per-frame path (< 1,000 cycles/frame). */
#include "game.h"
#include "sfx.h"

extern unsigned char __fastcall__ fast_b13_tile_at(unsigned char row);
extern unsigned char __fastcall__ fast_b13_plr_tiles(void);
extern unsigned char __fastcall__ fast_b13_step_ent(void);
extern void __fastcall__ fast_b13_oam(void);

#define MAX_CRUMBLE 6
#define MAX_SW_GATES 8

#define B13_TILES 0x01
#define B13_VSAW  0x02
#define B13_EX_HZ 0x04
#define B13_CRYS  0x08
#define B13_CHK3  0x10
#define B13_NINJA 0x20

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
static unsigned char sw_r[MAX_SW_GATES];
static unsigned char *b13_rp;
static unsigned char b13_r, b13_c, b13_i, b13_m, b13_t;
static unsigned int  b13_px0, b13_py0, b13_u1, b13_u2;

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
    b13_queue_tile(cc, cr, adv_custom_chr ? 0x69 : TILE_CRUMBLE_SHK);
}

/* fn = 0: Stage load init (PPU off) — scan Celeste tiles/entities and set adv_b13_mask. */
static void adv_celeste_init_b13(void) {
    unsigned char c, mask = adv_custom_chr ? (unsigned char)(adv_b13_mask & B13_TILES) : 0;
    adv_on_ice = 0;
    sw_tmr = 0;
    sw_cnt = 0;
    crm_act = 0;
    adv_chk3_hit = 0;
    for (c = 0; c < MAX_CRUMBLE; c++) crm_tmr[c] = 0;
    for (c = 0; c < MAX_ADV_PUPS; c++) {
        crys_tmr[c] = 0;
        if (adv.ap_type[c] == PUP_CRYSTAL) mask |= B13_CRYS;
    }
    for (c = 0; c < MAX_ADV_HAZARDS; c++) {
        if (adv.ah_active[c]) mask |= B13_VSAW;
    }
    for (c = 0; c < MAX_ADV_HAZARDS_EX; c++) {
        fb_tick2[c] = 0;
        if (ah2_active[c]) mask |= B13_EX_HZ;
    }
    for (c = 0; c < MAX_ADV_ENEMIES; c++) {
        if (adv.en_type[c] == EN_NINJA) { mask |= B13_NINJA; break; }
    }
    if (adv_chk3_x) mask |= B13_CHK3;
    if (!adv_custom_chr) {
        unsigned int stride = (adv.rows <= 26) ? 256U : ((adv.cols > 96) ? 128U : ((adv.cols > 64) ? 96U : 64U));
        unsigned char cols = adv.cols;
        unsigned char rows = adv.rows;
        b13_rp = arena_map;
        for (b13_r = 0; b13_r < rows; b13_r++) {
            for (b13_c = 0; b13_c < cols; b13_c++) {
                unsigned char t = b13_rp[b13_c];
                if (!t) continue;
                if (t == TILE_CRUMBLE || t == TILE_ICE || t == TILE_SPRING) {
                    mask |= B13_TILES;
                } else if (t == TILE_GATE) {
                    mask |= B13_TILES;
                    if (sw_cnt < MAX_SW_GATES) {
                        sw_c[sw_cnt] = b13_c;
                        sw_r[sw_cnt] = b13_r;
                        sw_cnt++;
                    }
                }
            }
            b13_rp += stride;
        }
    }
    adv_b13_mask = mask;
}

/* fn = 2: Arrow struck TILE_TARGET ('G') — open all 'D' gates for 4 seconds! */
static void adv_celeste_switch_b13(void) {
    unsigned char i;
    sw_tmr = 240;
    for (i = 0; i < sw_cnt; i++) {
        if (arena_map[b13_row_off(sw_r[i]) + sw_c[i]] == TILE_GATE) {
            b13_queue_tile(sw_c[i], sw_r[i], TILE_GATE_OPEN);
        }
    }
    b13_spawn_pt(adv.px + 4, adv.py, SPR_SPARK, 3);
    bank_sfx(SFX_POWERUP);
}

/* fn = 1: Per-frame tick (called from adv_step_b1 when !adv.boss_lock).
   Hot tile probes, hazards, crystals, and checkpoint scans run in BANK13 ASM (~450 cycles total)! */
static void adv_celeste_step_b13(void) {
    if (adv.boss_lock) return;
    b13_m = adv_b13_mask;

    /* 1..3. Slippery Ice, Bounce Springs, Crumble Blocks (~140 cycles in ASM!) */
    if (b13_m & B13_TILES) {
        b13_t = fast_b13_plr_tiles();
        if (b13_t & 1) {
            p_vy[0] = -76;
            p_ground[0] = 0;
            p_coyote[0] = 0;
            p_dash[0] = 0;
            p_dash_cd[0] = 0;
            p_airjump[0] = 1;
            b13_spawn_pt(adv.px + 2, adv.py + 10, SPR_SPARK, 3);
            bank_sfx(SFX_JUMP);
        }
        if (b13_t & 2) b13_trigger_crumble(zp_sx, zp_sy);
        if (b13_t & 4) b13_trigger_crumble(zp_st, zp_sa);

        if (crm_act) {
            b13_px0 = adv.px;
            b13_py0 = adv.py;
            for (b13_i = 0; b13_i < MAX_CRUMBLE; b13_i++) {
                b13_t = crm_tmr[b13_i];
                if (b13_t == 0) continue;
                if (b13_t <= 24) {
                    if (b13_t == 1) {
                        b13_queue_tile(crm_c[b13_i], crm_r[b13_i], TILE_EMPTY);
                        b13_spawn_pt((unsigned int)crm_c[b13_i] << 3,
                                     ARENA_Y_TOP + ((unsigned int)crm_r[b13_i] << 3), SPR_PUFF_S, 1);
                        bank_sfx(SFX_BREAK);
                        crm_tmr[b13_i] = 175;
                    } else {
                        crm_tmr[b13_i] = (unsigned char)(b13_t - 1);
                    }
                } else if (b13_t == 25) {
                    b13_u1 = (unsigned int)crm_c[b13_i] << 3;
                    b13_u2 = ARENA_Y_TOP + ((unsigned int)crm_r[b13_i] << 3);
                    if (b13_px0 + PLR_W <= b13_u1 || b13_px0 >= b13_u1 + 8 ||
                        b13_py0 + PLR_H <= b13_u2 || b13_py0 >= b13_u2 + 8) {
                        b13_queue_tile(crm_c[b13_i], crm_r[b13_i], TILE_CRUMBLE);
                        crm_tmr[b13_i] = 0;
                        if (crm_act) crm_act--;
                    }
                } else {
                    crm_tmr[b13_i] = (unsigned char)(b13_t - 1);
                }
            }
        }
    }

    /* 4. Target Switch Gate timer */
    if (sw_tmr > 0) {
        sw_tmr--;
        if (sw_tmr == 0 && sw_cnt > 0) {
            b13_px0 = adv.px;
            b13_py0 = adv.py;
            b13_t = 0;
            for (b13_i = 0; b13_i < sw_cnt; b13_i++) {
                b13_u1 = (unsigned int)sw_c[b13_i] << 3;
                b13_u2 = ARENA_Y_TOP + ((unsigned int)sw_r[b13_i] << 3);
                if (b13_px0 + PLR_W > b13_u1 && b13_px0 < b13_u1 + 8 &&
                    b13_py0 + PLR_H > b13_u2 && b13_py0 < b13_u2 + 8) {
                    b13_t = 1;
                    break;
                }
            }
            if (b13_t) {
                sw_tmr = 6;
            } else {
                for (b13_i = 0; b13_i < sw_cnt; b13_i++) {
                    b13_queue_tile(sw_c[b13_i], sw_r[b13_i], TILE_GATE);
                }
                bank_sfx(SFX_CLANG);
            }
        }
    }

    /* 5..8. Vertical Saws, Extra Hazards, Dash Crystals, Checkpoints (~300 cycles in ASM!) */
    b13_t = fast_b13_step_ent();
    if (!b13_t) return;

    if (b13_t & 0x01) bank_hurt_player(0);
    if (b13_t & 0x02) {
        b13_i = zp_st;
        b13_spawn_pt(adv.ap_x[b13_i], adv.ap_y[b13_i], SPR_SPARK, 3);
    }
    if (b13_t & 0x04) {
        b13_i = zp_sa;
        p_dash_cd[0] = 0;
        p_airjump[0] = 1;
        crys_tmr[b13_i] = 150;
        b13_spawn_pt(adv.ap_x[b13_i], adv.ap_y[b13_i], SPR_CATCH2, 3);
        bank_sfx(SFX_CATCH);
    }
    if (b13_t & 0x38) {
        if (b13_t & 0x08) {
            adv.chk_hit |= 1;
            adv.chk_anim = adv_custom_chr ? 32 : 14;
            b13_u1 = adv.chk_x; b13_u2 = adv.chk_y;
        } else if (b13_t & 0x10) {
            adv.chk_hit |= 2;
            adv.chk_anim = adv_custom_chr ? 32 : 14;
            b13_u1 = adv.chk2_x; b13_u2 = adv.chk2_y;
        } else {
            adv_chk3_hit = 1;
            adv.chk_anim = adv_custom_chr ? 32 : 14;
            b13_u1 = adv_chk3_x; b13_u2 = adv_chk3_y;
        }
        adv_cp_active = 1;
        adv_cp_stage = adv.stage;
        adv_cp_zone = adv.zone;
        adv_cp_x = b13_u1;
        adv_cp_y = b13_u2;
        adv.safe_x = b13_u1;
        adv.safe_y = b13_u2;
        b13_spawn_pt(b13_u1 + 4, b13_u2 - 6, SPR_SPARK, 3);
        b13_spawn_pt(b13_u1 + 4, b13_u2 + 2, SPR_SPARK, 0);
        bank_sfx(SFX_POWERUP);
    }
}

void __fastcall__ adv_b13_dispatch(unsigned char fn) {
    if (fn == 0)      adv_celeste_init_b13();
    else if (fn == 1) adv_celeste_step_b13();
    else if (fn == 2) adv_celeste_switch_b13();
    else              fast_b13_oam();
}
