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
extern unsigned char __fastcall__ fast_b13_springs_step(unsigned char cd);
extern void __fastcall__ fast_b13_portal_oam(void);
extern void __fastcall__ fast_b13_springs_oam(void);
extern void __fastcall__ fast_b13_drill_open(unsigned char cnt);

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

/* sw_flags bits defined in game.h */

unsigned char adv_on_ice;
unsigned char adv_spr_lock;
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

unsigned char sw_tmr;
unsigned char sw_cnt;
unsigned char sw_c[MAX_SW_GATES];
unsigned char sw_r[MAX_SW_GATES]; /* bit 7 = kind (0:'D', 1:'d'/sw), bits 0..6 = row */
unsigned char sw_flags;
unsigned char sw_q_idx;

unsigned char ic_cnt;
unsigned char ic_c[MAX_ICICLES];
unsigned char ic_r[MAX_ICICLES];
unsigned char ic_dy[MAX_ICICLES];
unsigned char ic_st[MAX_ICICLES]; /* bits 6..7 = state (0..3), bits 0..5 = timer */

static unsigned char b13_spr_cd;

static void b13_spawn_pt(unsigned int wx, unsigned int wy, unsigned char tile, unsigned char pal) {
    unsigned int d;
    for (zp_i = 0; zp_i < MAX_PARTICLES; zp_i++) {
        if (pt_tmr[zp_i] == 0) {
            pt_tmr[zp_i] = 12;
            adv_pwx[zp_i] = wx;
            adv_pwy[zp_i] = wy;
            d = wx - adv.cam_x;
            pt_x[zp_i] = (d > 248U) ? 255 : (unsigned char)d;
            d = wy - adv.cam_y;
            pt_y[zp_i] = (d >= 232U) ? 255 : (unsigned char)d;
            pt_tile[zp_i] = tile;
            pt_pal[zp_i] = pal;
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
    if (!tile) tile = adv_empty_tile_rc((unsigned char)(((cr & 1) << 1) | (cc & 1)));
    arena_map[b13_row_off(cr) + cc] = tile;
    if (adv.crack_q_cnt < 8) {
        adv.crack_q_c[adv.crack_q_cnt] = cc;
        adv.crack_q_r[adv.crack_q_cnt] = cr;
        adv.crack_q_cnt++;
    }
}

static void b13_trigger_crumble(unsigned char cc, unsigned char cr) {
    zp_px = 255;
    zp_py = 24;
    for (zp_i = 0; zp_i < MAX_CRUMBLE; zp_i++) {
        if (crm_tmr[zp_i] != 0) {
            if (crm_c[zp_i] == cc && crm_r[zp_i] == cr) return;
            if (crm_tmr[zp_i] == 24) zp_py = 23;
        } else if (zp_px == 255) {
            zp_px = zp_i;
        }
    }
    if (zp_px == 255) return;
    crm_c[zp_px] = cc;
    crm_r[zp_px] = cr;
    crm_tmr[zp_px] = zp_py;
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

unsigned char ah_mode[MAX_ADV_HAZARDS + MAX_ADV_HAZARDS_EX];
unsigned char en_src_id[MAX_ADV_ENEMIES];
unsigned char ah_src_id[MAX_ADV_HAZARDS_ALL];
unsigned char ap_src_id[MAX_ADV_PUPS];
unsigned char adv_str_buf[11];
unsigned char en_dead_bits[4];
unsigned char pup_got_bits[2];
unsigned char adv_str_bank;
unsigned char adv_str_en_cnt;
unsigned char adv_str_haz_cnt;
unsigned char adv_str_pup_cnt;
const AdvEnDef *adv_str_en_ptr;
const AdvEnDef *adv_str_haz_ptr;
const AdvPupDef *adv_str_pup_ptr;
unsigned char adv_str_cx;
unsigned char adv_str_cy;
unsigned char adv_str_st;
unsigned char adv_str_ri;

/* 16x16 Sonic Springs (1=UP 'S', 2=RIGHT '}', 3=LEFT '{') + 1-way saw wait in BSS
   (keeps BSS end <= $07BE so cc65 C stack at $07FF downward has 65+ clean bytes!). */
#pragma bss-name (push, "BSS")
unsigned char b13_spr_cnt;
unsigned char b13_spr_c[MAX_B13_SPRINGS];
unsigned char b13_spr_r[MAX_B13_SPRINGS];
unsigned char b13_spr_d[MAX_B13_SPRINGS];
unsigned char ah_wait[MAX_ADV_HAZARDS + MAX_ADV_HAZARDS_EX];
#pragma bss-name (pop)

/* fn = 0: Stage load init (PPU off) — scan Celeste/Multiverse tiles & entities. */
static void adv_celeste_init_b13(void) {
    unsigned char c, mask = adv_custom_chr ? (unsigned char)(adv_b13_mask & (B13_TILES | B13_ICICLE)) : 0;
    adv_on_ice = 0;
    adv_spr_lock = 0;
    if (b13_spr_cnt) mask |= B13_TILES;
    sw_tmr = 0;
    sw_cnt = 0;
    sw_flags = 0;
    sw_q_idx = 255;
    crm_act = 0;
    ic_cnt = 0;
    b13_spr_cd = 0;
    adv_chk3_hit = 0;
    bank_call_b9(0);
    for (c = 0; c < MAX_CRUMBLE; c++) crm_tmr[c] = 0;
    adv_ext_mask = 0;
    for (c = 0; c < MAX_ADV_PUPS; c++) {
        crys_tmr[c] = 0;
        if (adv.ap_type[c] != PUP_NONE) adv_ext_mask |= EXT_PUP;
        if (adv.ap_type[c] == PUP_CRYSTAL) mask |= B13_CRYS;
    }
    for (c = 0; c < MAX_ADV_HAZARDS; c++) {
        if (adv.ah_active[c] == HZ_PLAT || adv.ah_active[c] == HZ_VPLAT) mask |= B13_PLAT;
        else if (adv.ah_active[c] == HZ_GEYSER)                          adv_ext_mask |= EXT_GEYSER;
        else if (adv.ah_active[c])                                       mask |= B13_VSAW;
    }
    for (c = 0; c < MAX_ADV_HAZARDS_EX; c++) {
        fb_tick2[c] = 0;
        if (ah2_active[c] == HZ_PLAT || ah2_active[c] == HZ_VPLAT) mask |= B13_PLAT;
        else if (ah2_active[c] == HZ_GEYSER)                       adv_ext_mask |= EXT_GEYSER;
        else if (ah2_active[c])                                    mask |= B13_EX_HZ;
    }
    for (c = 0; c < MAX_ADV_ENEMIES; c++) {
        if (adv.en_type[c] == EN_NINJA) mask |= B13_NINJA;
        else if (adv.en_type[c] == EN_ONI) adv_ext_mask |= EXT_ONI;
        else if (adv.en_type[c] == EN_SKEL) adv_ext_mask |= EXT_SKEL;
        else if (adv.en_type[c] == EN_SPIDER) { mask |= B13_NINJA; adv_ext_mask |= EXT_SPIDER; }
    }
    if (adv_chk3_x) mask |= B13_CHK3;
    if (adv_custom_chr && (mask & B13_TILES)) {
        unsigned char rows = adv.rows, cols = adv.cols, rr, cc, tv;
        unsigned char *rp;
        for (rr = 0; rr < rows; rr++) {
            audio_pump_fixed();
            rp = arena_map + b13_row_off(rr);
            for (cc = 0; cc < cols; cc++) {
                tv = rp[cc];
                if (tv == TILE_PRISM_SW || tv == TILE_TIMED_DOOR) {
                    if (!(sw_flags & SWF_HAS_B)) {
                        zp_sx = 0;
                        for (zp_sy = 0; zp_sy < sw_cnt; zp_sy++) {
                            if (!(sw_r[zp_sy] & 0x80)) {
                                sw_c[zp_sx] = sw_c[zp_sy];
                                sw_r[zp_sx] = sw_r[zp_sy];
                                zp_sx++;
                            }
                        }
                        sw_cnt = zp_sx;
                        sw_flags |= SWF_HAS_B | SWF_DRILL_DOOR;
                    }
                    if (tv == TILE_TIMED_DOOR && sw_cnt < MAX_SW_GATES) {
                        sw_c[sw_cnt] = cc;
                        sw_r[sw_cnt] = (unsigned char)(rr | 0x80);
                        sw_cnt++;
                    }
                } else if ((tv == TILE_DRILL_DOOR || (tv == TILE_DRILL_SW && !(sw_flags & SWF_HAS_B))) && sw_cnt < MAX_SW_GATES) {
                    sw_flags |= SWF_DRILL_DOOR;
                    sw_c[sw_cnt] = cc;
                    sw_r[sw_cnt] = (tv == TILE_DRILL_SW) ? (unsigned char)(rr | 0x80) : rr;
                    sw_cnt++;
                }
            }
        }
    }
    if (!adv_custom_chr || (mask & B13_ICICLE)) {
        unsigned char rows = adv.rows, rr, fc;
        zp_st = adv_custom_chr ? 0x8C : 0;
        mask &= (unsigned char)(~B13_ICICLE);
        for (rr = 0; rr < rows; rr++) {
            audio_pump_fixed();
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

/* Switch activation moved to BANK9 (adv_switch_b9, fn=9) to keep PRG13 roomy. */

/* fn = 1: Per-frame tick (runs crumble/ice during boss_lock too; full mechanics outside boss_lock). */
static void adv_celeste_step_b13(void) {
    static unsigned char i, t, m, fl;
    static unsigned int px0, py0, u1, u2;
    m = adv_b13_mask;
    if (b13_spr_cd > 0) b13_spr_cd--;
    if (adv_spr_lock) {
        if (adv_spr_lock & 0x80) {
            if (p_vy[0] >= 0) adv_spr_lock = 0;
        } else {
            adv_spr_lock--;
        }
    }

    /* ON/OFF crush-safe pending flip + chunked VRAM queue flush (max 6 tiles/frame) */
    if (sw_flags & SWF_PEND) b13_apply_onoff();
    if (sw_q_idx < sw_cnt) {
        fl = 0;
        while (sw_q_idx < sw_cnt && adv.crack_q_cnt < 8 && fl < 6) {
            adv.crack_q_c[adv.crack_q_cnt] = sw_c[sw_q_idx];
            adv.crack_q_r[adv.crack_q_cnt] = (unsigned char)(sw_r[sw_q_idx] & 0x7F);
            adv.crack_q_cnt++;
            sw_q_idx++;
            fl++;
        }
        if (sw_q_idx >= sw_cnt) sw_q_idx = 255;
    }

    /* 1..3. Slippery Ice, 16x16 OAM Sonic Springs, Crumble Blocks */
    if (m & B13_TILES) {
        t = fast_b13_plr_tiles();
        if (t & 2) b13_trigger_crumble(zp_sx, zp_sy);
        if (t & 4) b13_trigger_crumble(zp_st, zp_sa);

        if (b13_spr_cnt && !adv.boss_lock) {
            t = fast_b13_springs_step(b13_spr_cd);
            if (t) {
                b13_spr_cd = (t == 1) ? 6 : 12;
                b13_spawn_pt(((unsigned int)zp_sx << 3) + 4,
                             ARENA_Y_TOP + ((unsigned int)zp_sy << 3) + 4, SPR_SPARK, 3);
                bank_sfx(SFX_JUMP);
            }
        }

        if (crm_act) {
            for (zp_px = 0; zp_px < MAX_CRUMBLE; zp_px++) {
                zp_st = crm_tmr[zp_px];
                if (zp_st == 0) continue;
                if (zp_st <= 24) {
                    if (zp_st == 1) {
                        b13_queue_tile(crm_c[zp_px], crm_r[zp_px], TILE_EMPTY);
                        b13_spawn_pt((unsigned int)crm_c[zp_px] << 3,
                                     ARENA_Y_TOP + ((unsigned int)crm_r[zp_px] << 3), SPR_PUFF_S, 1);
                        bank_sfx(SFX_BREAK);
                        crm_tmr[zp_px] = 175;
                    } else {
                        crm_tmr[zp_px] = (unsigned char)(zp_st - 1);
                    }
                } else if (zp_st == 25) {
                    u1 = (unsigned int)crm_c[zp_px] << 3;
                    u2 = ARENA_Y_TOP + ((unsigned int)crm_r[zp_px] << 3);
                    if (adv.px + PLR_W <= u1 || adv.px >= u1 + 8 ||
                        adv.py + PLR_H <= u2 || adv.py >= u2 + 8) {
                        b13_queue_tile(crm_c[zp_px], crm_r[zp_px], TILE_CRUMBLE);
                        crm_tmr[zp_px] = 0;
                        if (crm_act) crm_act--;
                    }
                } else {
                    crm_tmr[zp_px] = (unsigned char)(zp_st - 1);
                }
            }
        }
    }
    if (adv.boss_lock) return;

    /* 4. Target Switch timer (debounce in ON/OFF mode; 4s classic gate; 5s custom combo Gate 1) */
    if (sw_tmr > 0) {
        zp_st = ((sw_flags & (SWF_DRILL_DOOR | SWF_HAS_B)) == (SWF_DRILL_DOOR | SWF_HAS_B));
        if (!zp_st || !(frame_cnt & 1)) {
            sw_tmr--;
            if ((zp_st || !(sw_flags & (SWF_HAS_B | SWF_DRILL_DOOR))) && sw_tmr == 0 && sw_cnt > 0) {
                px0 = adv.px;
                py0 = adv.py;
                t = 0;
                for (i = 0; i < sw_cnt; i++) {
                    if (zp_st && !(sw_r[i] & 0x80)) continue;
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
                        if (zp_st && !(sw_r[i] & 0x80)) continue;
                        arena_map[b13_row_off((unsigned char)(sw_r[i] & 0x7F)) + sw_c[i]] =
                            zp_st ? TILE_TIMED_DOOR : TILE_GATE;
                    }
                    sw_q_idx = 0;
                    bank_sfx(SFX_CLANG);
                }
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
        if (!(adv_seen_pups & (1U << PUP_CRYSTAL))) {
            adv_seen_pups |= (1U << PUP_CRYSTAL);
            adv_pup_dlg = PUP_CRYSTAL;
        }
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

/* Portal OAM checks & sprite emission live completely in BANK13 ASM (fast_b13_portal_oam). */

/* ==========================================================================
   Bank 58/59 v6 Grand Multi-Row Coastal Panorama + 6-Mood Scenic Variety
   Lives in BANK13 (~7 KB headroom!), called once per stage load via
   adv_b13_dispatch(4) from adv_decode_rle_fixed (PPU off).
   ========================================================================== */
static const unsigned char b13_qinv[4] = { 0xFC, 0xF3, 0xCF, 0x3F };
static const unsigned char b13_qval[16] = {
    0x00, 0x00, 0x00, 0x00,
    0x01, 0x04, 0x10, 0x40,
    0x02, 0x08, 0x20, 0x80,
    0x03, 0x0C, 0x30, 0xC0
};
/* PPU-off load-time bitsets (only used in adv_b13_dispatch(4) during adv_load):
   reuse idle vram_buf (96B) to free 32 bytes of internal NES BSS! */
#define b13_for_bits (vram_buf)
#define b13_raw_bits (vram_buf + 16)
#define B13_BGET(arr, bx) (((arr)[(bx) >> 3] >> ((bx) & 7)) & 1)
#define B13_BSET(arr, bx) ((arr)[(bx) >> 3] |= (unsigned char)(1 << ((bx) & 7)))
#define B13_BCLR(arr, bx) ((arr)[(bx) >> 3] &= (unsigned char)~(1 << ((bx) & 7)))

static void b13_set_attr_rc(unsigned char r, unsigned char c, unsigned char pal4) {
    unsigned char sr = (unsigned char)(r + ARENA_ROW_OFF);
    unsigned char q = (unsigned char)((sr & 2) | ((c & 2) >> 1));
    unsigned int idx = (((unsigned int)sr >> 2) << 6) | (c >> 2);
    adv_attrs[idx] = (unsigned char)((adv_attrs[idx] & b13_qinv[q]) | b13_qval[pal4 | q]);
}

static unsigned char b13_2x2_empty(unsigned char r, unsigned char c) {
    unsigned char *p = arena_map + ((unsigned int)r << 8) + c;
    return (unsigned char)((p[0] | p[1] | p[256] | p[257]) == 0);
}

static unsigned char b13_is_pal0_tile(unsigned char t) {
    if (!t || t == TILE_PORTAL || t == TILE_SPIKE_L || t == TILE_SPIKE_R) return 1;
    if (t >= 0x7B && t <= 0x82) return 1;
    if (t == 0x8B || t == 0x8C) return 1;
    if (t == 0xB4 || t == 0xB5 || (t >= 0xC7 && t <= 0xCA)) return 1;
    return 0;
}

static unsigned char b13_is_kirby_gnd(unsigned char t) {
    return (unsigned char)(t >= 0x60 && t <= 0x68);
}

static unsigned char b13_is_gnd_or_slope(unsigned char t) {
    return (unsigned char)((t >= 0x60 && t <= 0x68) || t == 0x8D || t == 0x8E);
}

static unsigned char b13_is_cobble_brk(unsigned char t) {
    return (unsigned char)(t >= 0x69 && t <= 0x6C);
}

static unsigned char b13_blk_pure_gnd(unsigned char r, unsigned char c, unsigned char cols) {
    unsigned char sr = (unsigned char)(r + ARENA_ROW_OFF);
    signed char ar = (signed char)((sr & 0xFE) - ARENA_ROW_OFF);
    unsigned char ac = (unsigned char)(c & 0xFE);
    unsigned char dr, dc, t;
    for (dr = 0; dr < 2; dr++) {
        signed char rr = (signed char)(ar + dr);
        if (rr < 0 || rr >= 26) continue;
        for (dc = 0; dc < 2; dc++) {
            unsigned char cc = (unsigned char)(ac + dc);
            if (cc >= cols) continue;
            t = arena_map[((unsigned int)rr << 8) + cc];
            if (t && !b13_is_gnd_or_slope(t)) return 0;
        }
    }
    return 1;
}

static unsigned char b13_is_upper_for(unsigned char t) {
    return (unsigned char)(t == 0x24 || t == 0x25 || t == 0xAF || t == 0xB1 ||
        t == 0xBB || t == 0xBC || (t >= 0xC2 && t <= 0xC6));
}

static unsigned char b13_span_clear(unsigned char r0, unsigned char c0, unsigned char nblk) {
    unsigned char i;
    for (i = 0; i < nblk; i++) {
        if (!b13_2x2_empty(r0, (unsigned char)(c0 + (i << 1)))) return 0;
    }
    return 1;
}

static void b13_apply_spans_off(unsigned char c0, signed char roff, const unsigned char *s) {
    unsigned char r, dx, n, i, *p;
    while (*s != 0xFF) {
        r = (unsigned char)((signed char)(*s++) + roff);
        dx = *s++;
        n = *s++;
        p = arena_map + ((unsigned int)r << 8) + c0 + dx;
        for (i = 0; i < n; i++) {
            p[i] = *s++;
            if (!((dx + i) & 1) || i == 0) b13_set_attr_rc(r, (unsigned char)(c0 + dx + i), 0);
        }
    }
}

static const unsigned char b13_mega_stream[] = {
    12, 14, 2,  0xCB, 0xCC,
    13,  3, 2,  0x27, 0x28,
    13, 13, 4,  0xCD, 0xCE, 0xCF, 0xD0,
    14,  2, 4,  0xCD, 0x29, 0x01, 0xD0,
    14, 12, 6,  0x2A, 0x3B, 0x3B, 0x3B, 0x3B, 0x3C,
    15,  1, 7,  0x2A, 0x3B, 0x3B, 0x3B, 0x3C, 0xD1, 0xD0,
    15, 11, 8,  0xCD, 0x01, 0x29, 0x01, 0x01, 0x01, 0x01, 0xD0,
    16,  1, 7,  0xCD, 0x29, 0x01, 0x01, 0x01, 0x29, 0x01,
    16, 10,10,  0xCD, 0x01, 0x29, 0x01, 0x01, 0x01, 0x29, 0x01, 0x01, 0xD0,
    17,  0,20,  0xCD,0x01, 0x22,0xB0,0xB0,0xB0,0xB0,0x23, 0x3D,0x3E, 0x22,0xB0,0xB0,0xB0,0xB0,0xB0,0xB0,0x23, 0x01,0x01,
    18,  0,20,  0x01,0x01, 0x24,0xAF,0xB1,0xAF,0xB1,0x25, 0x3F,0x2B, 0x24,0xAF,0xB1,0xAF,0xB1,0xAF,0xB1,0x25, 0x01,0x01,
    19,  8, 2,  0x3F, 0x2B,
    20,  8, 2,  0x2C, 0x2F,
    0xFF
};
static const unsigned char b13_med_fuji_top[] = {
    14, 3, 2,  0xCB, 0xCC,
    15, 2, 4,  0xCD, 0xCE, 0xCF, 0xD0,
    0xFF
};
static const unsigned char b13_med_alp_top[] = {
    14, 3, 2,  0x27, 0x28,
    15, 2, 4,  0xCD, 0x29, 0x01, 0xD0,
    0xFF
};
static const unsigned char b13_med_body[] = {
    16, 1, 6,  0x2A, 0x3B, 0x3B, 0x3B, 0x3B, 0x3C,
    17, 0, 8,  0xCD, 0x01, 0x22, 0xB0, 0xB0, 0x23, 0x01, 0xD0,
    18, 0, 8,  0x01, 0x01, 0x24, 0xAF, 0xB1, 0x25, 0x01, 0x01,
    0xFF
};

static void adv_paint_simple_horizon_b13(void) {
    unsigned char cols = adv.cols, rows = adv.rows, max_c, nbx, bx, c, fy, mtn_kind, ph, i;
    unsigned char u0, u1, t0, t1, t2, t3, is_l, is_r, up0, up1, is_spider, do_sc = zp_tmp;
    unsigned char *p, *p_up;

    if (rows != 26) return;
    is_spider = (unsigned char)(adv.stage == 2 && !adv.has_portal);
    max_c = (unsigned char)(cols & 0xFE);
    if (is_spider) {
        if (max_c > 196) max_c = 196;
    } else if (!adv.has_portal && adv.stage == 1 && adv.boss_col > 0 && adv.boss_col < max_c) {
        max_c = (unsigned char)(adv.boss_col & 0xFE);
    }
    nbx = (unsigned char)(max_c >> 1);

    /* Pass A: Full-stage Kirby Seamless Jade-Mint Turf Auto-Tiler (0x60..0x68 & slopes 0x8D..0x8E, Pal 1) */
    /* Output tiles stay in 0x60..0x68, so b13_is_kirby_gnd() is 100% invariant in-place with zero RAM buffer! */
    for (fy = 0; fy < 26; fy++) {
        p = arena_map + ((unsigned int)fy << 8);
        for (c = 0; c < cols; c++) {
            audio_pump_fixed();
            u0 = p[c];
            if (b13_is_kirby_gnd(u0)) {
                unsigned char up_s, dn_s, lt_s, rt_s, nt;
                up_s = (unsigned char)(fy > 0 && (b13_is_gnd_or_slope(*(p - 256 + c)) || b13_is_cobble_brk(*(p - 256 + c))));
                dn_s = (unsigned char)(fy == 25 || b13_is_kirby_gnd(p[256 + c]) || b13_is_cobble_brk(p[256 + c]));
                lt_s = (unsigned char)(c == 0 || b13_is_gnd_or_slope(p[c - 1]));
                rt_s = (unsigned char)((unsigned char)(c + 1) == cols || b13_is_gnd_or_slope(p[c + 1]));
                if (!up_s) {
                    if (!lt_s && rt_s) nt = 0x66;
                    else if (!rt_s && lt_s) nt = 0x67;
                    else if (!dn_s) nt = 0x65;
                    else nt = 0x64;
                } else {
                    if (!lt_s && !rt_s) nt = 0x68;
                    else if (!lt_s) nt = 0x62;
                    else if (!rt_s) nt = 0x63;
                    else if (!dn_s) nt = 0x61;
                    else nt = 0x60;
                }
                p[c] = nt;
                if (b13_blk_pure_gnd(fy, c, cols)) b13_set_attr_rc(fy, c, 4);
            } else if ((u0 == 0x8D || u0 == 0x8E) && b13_blk_pure_gnd(fy, c, cols)) {
                b13_set_attr_rc(fy, c, 4);
            }
        }
    }
    if (!do_sc) return;

    /* Pass B1..B3: Adaptive Multi-Tier Horizon across Coastal (19), Mid-Terrace (17) & High Plateau (15)! */
    {
        unsigned char band, base_r, r_m2, r_m4, r_m6;
        signed char roff;
        mtn_kind = 0;
        for (band = 0; band < 3; band++) {
            base_r = (unsigned char)(19 - (band << 1));
            r_m2 = (unsigned char)(base_r - 2);
            r_m4 = (unsigned char)(base_r - 4);
            r_m6 = (unsigned char)(base_r - 6);
            roff = (signed char)(base_r - 19);

            for (bx = 0; bx < 16; bx++) {
                b13_raw_bits[bx] = 0;
                b13_for_bits[bx] = 0;
            }
            for (bx = 0; bx < nbx; bx++) {
                c = (unsigned char)(bx << 1);
                if (!b13_2x2_empty(base_r, c)) continue;
                if (band > 0) {
                    p = arena_map + ((unsigned int)(base_r + 2) << 8) + c;
                    if (!b13_is_kirby_gnd(p[0]) || !b13_is_kirby_gnd(p[1])) continue;
                }
                B13_BSET(b13_raw_bits, bx);
            }
            audio_pump_fixed();
            for (bx = 0; bx < nbx; bx++) {
                if (B13_BGET(b13_raw_bits, bx) &&
                    (bx == 0 || B13_BGET(b13_raw_bits, (unsigned char)(bx - 1))) &&
                    ((unsigned char)(bx + 1) >= nbx || B13_BGET(b13_raw_bits, (unsigned char)(bx + 1)))) {
                    B13_BSET(b13_for_bits, bx);
                }
            }
            for (bx = 0; bx < nbx; bx++) {
                if (B13_BGET(b13_for_bits, bx)) {
                    if (!((bx > 0 && B13_BGET(b13_for_bits, (unsigned char)(bx - 1))) ||
                          ((unsigned char)(bx + 1) < nbx && B13_BGET(b13_for_bits, (unsigned char)(bx + 1))))) {
                        B13_BCLR(b13_for_bits, bx);
                    }
                }
            }

            for (bx = 0; (unsigned char)(bx + 2) < nbx; bx++) {
                unsigned char run = 0, mood;
                audio_pump_fixed();
                c = (unsigned char)(bx << 1);
                while ((unsigned char)(bx + run) < nbx && run < 10 &&
                       B13_BGET(b13_for_bits, (unsigned char)(bx + run))) {
                    run++;
                }
                if (run < 3) continue;
                if (bx > 0 && !b13_2x2_empty(r_m2, (unsigned char)(c - 2))) continue;

                mood = (unsigned char)(mtn_kind % ((band == 0) ? 6 : 5));

                if (band == 0 && mood == 5 && run >= 4) {
                    for (i = 0; i < 3; i++) B13_BCLR(b13_for_bits, (unsigned char)(bx + i));
                    mtn_kind++;
                    bx = (unsigned char)(bx + 3);
                    continue;
                }

                if (mood == 2) {
                    mtn_kind++;
                    bx = (unsigned char)(bx + ((run > 5) ? 5 : run));
                    continue;
                }

                if (mood == 1 || mood == 3) {
                    unsigned char hw = (run >= 6) ? 4 : 2;
                    unsigned char hx = (unsigned char)(bx + ((run > hw) ? 1 : 0));
                    unsigned char hc = (unsigned char)(hx << 1);
                    if (b13_span_clear(r_m2, hc, hw) &&
                        (hx == 0 || b13_2x2_empty(r_m2, (unsigned char)(hc - 2))) &&
                        ((unsigned char)(hx + hw) >= nbx || b13_2x2_empty(r_m2, (unsigned char)(hc + (hw << 1))))) {
                        for (i = 0; i < hw; i++) {
                            unsigned char xc = (unsigned char)(hc + (i << 1));
                            t0 = (i == 0) ? 0xB2 : 0xAE;
                            t1 = (i + 1 == hw) ? 0xB3 : 0xAE;
                            t2 = 0xAF;
                            t3 = 0xB1;
                            if (mood == 1 && hw >= 4) {
                                if (i == 1) { t0 = 0xBA; t2 = 0xBB; t3 = 0xC2; }
                                else if (i == 2) { t2 = 0xC3; t3 = 0xC4; }
                            } else if (mood == 1 && i == 0) {
                                t2 = 0xBC; t3 = 0xC2;
                            }
                            p = arena_map + ((unsigned int)r_m2 << 8) + xc;
                            p[0] = t0; p[1] = t1;
                            p[256] = t2; p[257] = t3;
                            b13_set_attr_rc(r_m2, xc, 4);
                        }
                        mtn_kind++;
                        bx = (unsigned char)(hx + hw + 1);
                        continue;
                    }
                }

                /* Twin-Peak Waterfall ONLY at coastal level (band==0) AND ONLY when sparkling sea is directly below splash (c+8..c+9)! */
                if (band == 0 && run >= 10 &&
                    !b13_is_kirby_gnd(arena_map[(21U << 8) + c + 8]) &&
                    !b13_is_kirby_gnd(arena_map[(21U << 8) + c + 9]) &&
                    ((unsigned char)(bx + 10) >= nbx || b13_2x2_empty(17, (unsigned char)(c + 20))) &&
                    b13_span_clear(17, c, 10) && b13_span_clear(15, c, 10) &&
                    b13_span_clear(13, c, 10) && b13_2x2_empty(11, (unsigned char)(c + 14))) {
                    b13_apply_spans_off(c, 0, b13_mega_stream);
                    for (i = 2; i <= 6; i = (unsigned char)(i + 2)) b13_set_attr_rc(17, (unsigned char)(c + i), 4);
                    for (i = 10; i <= 16; i = (unsigned char)(i + 2)) b13_set_attr_rc(17, (unsigned char)(c + i), 4);
                    B13_BCLR(b13_for_bits, (unsigned char)(bx + 4));
                    mtn_kind++;
                    bx = (unsigned char)(bx + 11);
                    continue;
                }

                if (run >= 4 &&
                    ((unsigned char)(bx + 4) >= nbx || b13_2x2_empty(r_m2, (unsigned char)(c + 8))) &&
                    b13_span_clear(r_m2, c, 4) && b13_span_clear(r_m4, c, 4) &&
                    b13_2x2_empty(r_m6, (unsigned char)(c + 2)) && b13_2x2_empty(r_m6, (unsigned char)(c + 4))) {
                    b13_apply_spans_off(c, roff, (mood == 4) ? b13_med_alp_top : b13_med_fuji_top);
                    b13_apply_spans_off(c, roff, b13_med_body);
                    b13_set_attr_rc(r_m2, (unsigned char)(c + 2), 4);
                    b13_set_attr_rc(r_m2, (unsigned char)(c + 4), 4);
                    mtn_kind++;
                    bx = (unsigned char)(bx + 5);
                    continue;
                }

                if (b13_span_clear(r_m2, c, 3) &&
                    ((unsigned char)(bx + 3) >= nbx || b13_2x2_empty(r_m2, (unsigned char)(c + 6)))) {
                    unsigned char use_alp = (unsigned char)(mood == 4);
                    if (!use_alp && !b13_2x2_empty(r_m4, (unsigned char)(c + 2))) use_alp = 1;
                    p = arena_map + ((unsigned int)r_m2 << 8) + c;
                    if (!use_alp) {
                        p_up = arena_map + ((unsigned int)(base_r - 3) << 8) + c;
                        p_up[2] = 0xCB; p_up[3] = 0xCC;
                        b13_set_attr_rc(r_m4, (unsigned char)(c + 2), 0);
                        p[1] = 0xCD; p[2] = 0xCE; p[3] = 0xCF; p[4] = 0xD0;
                    } else {
                        p[1] = 0xD1; p[2] = 0xD2; p[3] = 0xD1; p[4] = 0xD0;
                    }
                    p[256] = 0xCD; p[257] = 0x01; p[258] = 0x01;
                    p[259] = 0x01; p[260] = 0x01; p[261] = 0xD0;
                    b13_set_attr_rc(r_m2, c, 0);
                    b13_set_attr_rc(r_m2, (unsigned char)(c + 2), 0);
                    b13_set_attr_rc(r_m2, (unsigned char)(c + 4), 0);
                    mtn_kind++;
                    bx = (unsigned char)(bx + 4);
                }
            }

            /* Pass B3: Seamless Pine Forest + Villages Stamped On Forest (rows base_r..base_r+1, Pal 1) */
            for (bx = 0; bx < nbx; bx++) {
                audio_pump_fixed();
                if (!B13_BGET(b13_for_bits, bx)) continue;
                c = (unsigned char)(bx << 1);
                is_l = (unsigned char)(bx == 0 || !B13_BGET(b13_for_bits, (unsigned char)(bx - 1)));
                is_r = (unsigned char)((unsigned char)(bx + 1) >= nbx || !B13_BGET(b13_for_bits, (unsigned char)(bx + 1)));
                p_up = arena_map + ((unsigned int)(base_r - 1) << 8) + c;
                u0 = p_up[0];
                u1 = p_up[1];
                up0 = b13_is_upper_for(u0);
                up1 = b13_is_upper_for(u1);

                if (up0)             t0 = 0xB1;
                else if (u0 == 0xCD) t0 = 0xB6;
                else if (u0 == 0xD0) t0 = 0xB7;
                else if (u0)         t0 = 0xB0;
                else if (is_l)       t0 = 0xB2;
                else                 t0 = 0xAE;

                if (up1)             t1 = 0xAF;
                else if (u1 == 0xCD) t1 = 0xB6;
                else if (u1 == 0xD0) t1 = 0xB7;
                else if (u1)         t1 = 0xB0;
                else if (is_r)       t1 = 0xB3;
                else                 t1 = 0xAE;

                t2 = 0xB8;
                t3 = 0xB9;
                if (!is_l && !is_r) {
                    ph = (unsigned char)(bx & 7);
                    if (ph == 1) {
                        t2 = 0xBC; t3 = 0xC2;
                    } else if (ph == 2) {
                        if (up0) {
                            t0 = 0x26; t2 = 0xBB; t3 = 0xC2;
                        } else if (!u0) {
                            t0 = 0xBA; t2 = 0xBB; t3 = 0xC2;
                        } else {
                            t2 = 0xC3; t3 = 0xC4;
                        }
                    } else if (ph == 3) {
                        t2 = 0xC3; t3 = 0xC4;
                    } else if (ph == 4) {
                        t2 = 0xC5; t3 = 0xC6;
                    }
                }
                p = arena_map + ((unsigned int)base_r << 8) + c;
                p[0] = t0; p[1] = t1;
                p[256] = t2; p[257] = t3;
                b13_set_attr_rc(base_r, c, 4);
            }
        }
    }

    /* Pass B4: Continuous Sparkling Kirby Sea (rows 21..25 = screen rows 24..28, Pal 0) */
    for (c = 0; c < max_c; c = (unsigned char)(c + 2)) {
        audio_pump_fixed();
        for (fy = 21; fy <= 23; fy = (unsigned char)(fy + 2)) {
            p = arena_map + ((unsigned int)fy << 8) + c;
            if (b13_is_pal0_tile(p[0]) && b13_is_pal0_tile(p[1]) &&
                b13_is_pal0_tile(p[256]) && b13_is_pal0_tile(p[257])) {
                if (fy == 21) {
                    if (!p[0]) p[0] = 0xC7;
                    if (!p[1]) p[1] = 0xC8;
                    if (!p[256]) p[256] = 0xC9;
                    if (!p[257]) p[257] = 0xCA;
                } else {
                    if (!p[0]) p[0] = 0xCA;
                    if (!p[1]) p[1] = 0xC9;
                    if (!p[256]) p[256] = 0xB4;
                    if (!p[257]) p[257] = 0xB5;
                }
                b13_set_attr_rc(fy, c, 0);
            }
        }
        p = arena_map + (25U << 8) + c;
        if (b13_is_pal0_tile(p[0]) && b13_is_pal0_tile(p[1])) {
            if (!p[0]) p[0] = 0xB5;
            if (!p[1]) p[1] = 0xB4;
            b13_set_attr_rc(25, c, 0);
        }
    }
}

void __fastcall__ adv_b13_dispatch(unsigned char fn) {
    if (fn == 0)      adv_celeste_init_b13();
    else if (fn == 1) adv_celeste_step_b13();
    else if (fn == 4) adv_paint_simple_horizon_b13();
    else {
        if (adv_b13_mask & 0xDE) fast_b13_oam();
        fast_b13_portal_oam();
        fast_b13_springs_oam();
    }
}
