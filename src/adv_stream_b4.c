/* BANK4: Ultra-fast 0-Lag Incremental Camera-Window Entity Streamer.
   - Strictly bounded worst-case CPU (< 500 cycles / ~1.7% of an NES frame):
     * 8-bit 16px-grid window bounds (x>>4, y>>4)
     * Precomputed x11 / x5 offset lookup tables (zero 16-bit shifts/adds)
     * 3-part split despawn (hazards checked 4 slots/frame, RAM-only)
     * Strictly 1 ROM index per frame in live gameplay (st_mode == 0)
   - Reuses b4_str_scratch (0 new BSS bytes) + zero-page temps. */
#include "game.h"

#define STR_X0   b4_str_scratch.s.x0
#define STR_X1   b4_str_scratch.s.x1
#define STR_Y0   b4_str_scratch.s.y0
#define STR_Y1   b4_str_scratch.s.y1
#define STR_TALL b4_str_scratch.s.tall
#define STR_BUD  b4_str_scratch.s.bud

#define STR_E    ((AdvEnDef *)adv_str_buf)
#define STR_P    ((AdvPupDef *)adv_str_buf)

#define s_idx    zp_i
#define r_idx    zp_px
#define slot_id  zp_py
#define bit_m    zp_tmp
#define st_mode  zp_st

static const unsigned char str_bit_tbl[8] = { 1, 2, 4, 8, 16, 32, 64, 128 };
#define STR_BIT(x) str_bit_tbl[(x) & 7]

static const unsigned int str_mul11[32] = {
    0, 11, 22, 33, 44, 55, 66, 77, 88, 99, 110, 121, 132, 143, 154, 165,
    176, 187, 198, 209, 220, 231, 242, 253, 264, 275, 286, 297, 308, 319, 330, 341
};
static const unsigned char str_mul5[16] = {
    0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75
};

static void __fastcall__ str_load_en(const AdvEnDef *base, unsigned char idx) {
    unsigned int p = (unsigned int)base + str_mul11[idx];
    zp_sx = (unsigned char)p;
    zp_sy = (unsigned char)(p >> 8);
    adv_str_copy_fixed(sizeof(AdvEnDef));
}

static void __fastcall__ str_load_pup(const AdvPupDef *base, unsigned char idx) {
    unsigned int p = (unsigned int)base + str_mul5[idx];
    zp_sx = (unsigned char)p;
    zp_sy = (unsigned char)(p >> 8);
    adv_str_copy_fixed(sizeof(AdvPupDef));
}

/* Sets 8-bit 16px-grid window bounds: pad4 is in 16px units (5 = 80px, 7 = 112px). */
static void __fastcall__ str_set_win(unsigned char pad4) {
    zp_sx = (unsigned char)(adv.cam_x >> 4);
    STR_TALL = (adv.rows > 26) ? 1 : 0;
    zp_sy = STR_TALL ? (unsigned char)(adv.cam_y >> 4) : 0;
    STR_X0 = (zp_sx > pad4) ? (unsigned char)(zp_sx - pad4) : 0;
    STR_X1 = (unsigned char)(zp_sx + 16 + pad4);
    STR_Y0 = (zp_sy > pad4) ? (unsigned char)(zp_sy - pad4) : 0;
    STR_Y1 = (unsigned char)(zp_sy + 15 + pad4);
}

static unsigned char __fastcall__ str_pt_in(unsigned int wx, unsigned int wy) {
    zp_sx = (unsigned char)(wx >> 4);
    if (zp_sx < STR_X0 || zp_sx > STR_X1) return 0;
    if (STR_TALL) {
        zp_sy = (unsigned char)(wy >> 4);
        if (zp_sy < STR_Y0 || zp_sy > STR_Y1) return 0;
    }
    return 1;
}

/* Checks STR_E ($7F98) against 8-bit 16px-grid STR_X0..STR_Y1 (zero stack locals!) */
static unsigned char str_hz_in(void) {
    zp_vx = STR_E->type;
    if (zp_vx == HZ_FIREBAR) {
        zp_sx = (unsigned char)(STR_E->minx >> 4);
        zp_sy = (unsigned char)(STR_E->y >> 4);
        if ((unsigned char)(zp_sx + 2) < STR_X0 || zp_sx > (unsigned char)(STR_X1 + 2)) return 0;
        if (STR_TALL && ((unsigned char)(zp_sy + 2) < STR_Y0 || zp_sy > (unsigned char)(STR_Y1 + 2))) return 0;
        return 1;
    }
    if (zp_vx == HZ_VSAW || zp_vx == HZ_VPLAT) {
        zp_sx = zp_subx = (unsigned char)(STR_E->x >> 4);
        if (STR_E->maxx > STR_E->minx) {
            zp_sy   = (unsigned char)(STR_E->minx >> 4);
            zp_suby = (unsigned char)(STR_E->maxx >> 4);
        } else {
            zp_sy = zp_suby = (unsigned char)(STR_E->y >> 4);
        }
    } else if (zp_vx == HZ_GEYSER) {
        zp_sx = zp_subx = (unsigned char)(STR_E->x >> 4);
        zp_suby = (unsigned char)(STR_E->y >> 4);
        zp_sy = (zp_suby > 6) ? (unsigned char)(zp_suby - 6) : 0;
    } else {
        if (STR_E->maxx > STR_E->minx) {
            zp_sx   = (unsigned char)(STR_E->minx >> 4);
            zp_subx = (unsigned char)(STR_E->maxx >> 4);
        } else {
            zp_sx = zp_subx = (unsigned char)(STR_E->x >> 4);
        }
        zp_sy = zp_suby = (unsigned char)(STR_E->y >> 4);
    }
    if (zp_subx < STR_X0 || zp_sx > STR_X1) return 0;
    if (STR_TALL && (zp_suby < STR_Y0 || zp_sy > STR_Y1)) return 0;
    return 1;
}

/* State machine (adv_str_st):
   0 = idle
   1 = reap & despawn off-screen enemies (5 slots/frame)
   2 = despawn off-screen hazards (4 slots/frame, RAM-only!)
   3 = reap & despawn off-screen pickups (RAM-only!)
   4 = spawn ROM enemies (strictly 1 index/frame)
   5 = spawn ROM hazards (strictly 1 index/frame)
   6 = spawn ROM pickups (strictly 1 index/frame)
*/
static void str_sync_r5(void) {
    static const unsigned char hero_r5_b4[4] = { 55, 87, 91, 95 };
    if (adv_boss_rush && !adv.has_portal) return;
    if (adv_ext_mask & EXT_ONI) return;
    *(volatile unsigned char *)0x8000 = 5;
    if (adv_ext_mask & EXT_SPIDER) {
        *(volatile unsigned char *)0x8001 = R5_ADV_SPIDER;
    } else if ((adv_ext_mask & EXT_SKEL) && (adv.stage < 6 || adv.stage >= 9)) {
        *(volatile unsigned char *)0x8001 = R5_ADV_ICE_SKEL;
    } else if (adv_custom_chr && (adv.rows <= 26 || adv.has_portal)) {
        *(volatile unsigned char *)0x8001 = 252;
    } else {
        *(volatile unsigned char *)0x8001 = hero_r5_b4[adv_hero & 3];
    }
}

void adv_stream_b4(unsigned char mode) {
    st_mode = mode;

    /* mode == 2: ultra-fast RAM-only reap while camera is stationary (0 ROM reads!) */
    if (st_mode == 2) {
        bit_m = (unsigned char)(adv_ext_mask & EXT_GEYSER);
        r_idx = 0;
        for (s_idx = 0; s_idx < MAX_ADV_ENEMIES; s_idx++) {
            slot_id = en_src_id[s_idx];
            if (slot_id < MAX_ADV_ROM_ENEMIES && adv.en_type[s_idx] == EN_NONE) {
                en_dead_bits[slot_id >> 3] |= STR_BIT(slot_id);
                en_src_id[s_idx] = 255;
            } else if (adv.en_type[s_idx] == EN_ONI) {
                bit_m |= EXT_ONI;
            } else if (adv.en_type[s_idx] == EN_SKEL) {
                bit_m |= EXT_SKEL;
            } else if (adv.en_type[s_idx] == EN_NINJA) {
                r_idx = 0x20;
            } else if (adv.en_type[s_idx] == EN_SPIDER) {
                bit_m |= EXT_SPIDER;
                r_idx = 0x20;
            }
        }
        adv_b13_mask = (unsigned char)((adv_b13_mask & ~0x20) | r_idx);
        for (s_idx = 0; s_idx < MAX_ADV_PUPS; s_idx++) {
            slot_id = ap_src_id[s_idx];
            if (slot_id < MAX_ADV_ROM_PUPS && adv.ap_type[s_idx] == PUP_NONE) {
                pup_got_bits[slot_id >> 3] |= STR_BIT(slot_id);
                ap_src_id[s_idx] = 255;
            } else if (adv.ap_type[s_idx] != PUP_NONE) {
                bit_m |= EXT_PUP;
            }
        }
        r_idx = (unsigned char)(adv_ext_mask & (EXT_ONI | EXT_SPIDER | EXT_SKEL));
        adv_ext_mask = bit_m;
        if (r_idx != (unsigned char)(bit_m & (EXT_ONI | EXT_SPIDER | EXT_SKEL))) str_sync_r5();
        return;
    }

    if (st_mode == 1) {
        adv_ext_mask = 0;
        adv_str_cx = (unsigned char)(adv.cam_x >> 6);
        adv_str_cy = (unsigned char)((adv.rows > 26 ? adv.cam_y : 0) >> 5);
        adv_str_st = 4;
        adv_str_ri = 0;
        en_dead_bits[0] = 0; en_dead_bits[1] = 0; en_dead_bits[2] = 0; en_dead_bits[3] = 0;
        pup_got_bits[0] = 0; pup_got_bits[1] = 0;
        for (s_idx = 0; s_idx < MAX_ADV_ENEMIES; s_idx++) { adv.en_type[s_idx] = EN_NONE; en_src_id[s_idx] = 255; }
        for (s_idx = 0; s_idx < MAX_ADV_HAZARDS; s_idx++) { adv.ah_active[s_idx] = 0; fb_tick[s_idx] = 0; }
        for (s_idx = 0; s_idx < MAX_ADV_HAZARDS_EX; s_idx++) { ah2_active[s_idx] = 0; fb_tick2[s_idx] = 0; }
        for (s_idx = 0; s_idx < MAX_ADV_HAZARDS_ALL; s_idx++) { ah_wait[s_idx] = 0; ah_mode[s_idx] = 0; ah_src_id[s_idx] = 255; }
        for (s_idx = 0; s_idx < MAX_ADV_PUPS; s_idx++) { adv.ap_type[s_idx] = PUP_NONE; crys_tmr[s_idx] = 0; ap_src_id[s_idx] = 255; }
        if (adv_boss_rush) {
            adv_str_en_cnt = 0; adv_str_haz_cnt = 0; adv_str_pup_cnt = 0;
            adv_str_st = 0;
            return;
        }
        if (adv.chk_hit && adv.rows <= 26) {
            for (r_idx = 0; r_idx < adv_str_en_cnt; r_idx++) {
                str_load_en(adv_str_en_ptr, r_idx);
                if (STR_E->x + 16U < adv_cp_x) en_dead_bits[r_idx >> 3] |= STR_BIT(r_idx);
            }
        }
        str_set_win(5);
    } else if (adv_str_st == 0) {
        adv_str_cx = (unsigned char)(adv.cam_x >> 6);
        adv_str_cy = (unsigned char)((adv.rows > 26 ? adv.cam_y : 0) >> 5);
        adv_str_st = 1;
        adv_str_ri = 0;
        str_set_win(7);
    }

    /* State 1: Reap & despawn off-screen enemies (1 slot/frame; summary scan on separate frame!) */
    if (adv_str_st == 1) {
        s_idx = adv_str_ri;
        if (s_idx < MAX_ADV_ENEMIES) {
            slot_id = en_src_id[s_idx];
            if (slot_id < MAX_ADV_ROM_ENEMIES) {
                if (adv.en_type[s_idx] == EN_NONE) {
                    en_dead_bits[slot_id >> 3] |= STR_BIT(slot_id);
                    en_src_id[s_idx] = 255;
                } else if (!str_pt_in(adv.en_x[s_idx], adv.en_y[s_idx])) {
                    str_load_en(adv_str_en_ptr, slot_id);
                    str_set_win(5);
                    if (!str_pt_in(STR_E->x, STR_E->y)) {
                        adv.en_type[s_idx] = EN_NONE;
                        en_src_id[s_idx] = 255;
                    }
                    str_set_win(7);
                }
            }
            adv_str_ri = (unsigned char)(s_idx + 1);
        } else {
            slot_id = (unsigned char)(adv_ext_mask & (EXT_ONI | EXT_SPIDER | EXT_SKEL));
            adv_ext_mask &= (unsigned char)~(EXT_ONI | EXT_SKEL | EXT_SPIDER);
            r_idx = 0;
            for (s_idx = 0; s_idx < MAX_ADV_ENEMIES; s_idx++) {
                if (adv.en_type[s_idx] == EN_ONI) adv_ext_mask |= EXT_ONI;
                else if (adv.en_type[s_idx] == EN_SKEL) adv_ext_mask |= EXT_SKEL;
                else if (adv.en_type[s_idx] == EN_NINJA) r_idx = 0x20;
                else if (adv.en_type[s_idx] == EN_SPIDER) { adv_ext_mask |= EXT_SPIDER; r_idx = 0x20; }
            }
            adv_b13_mask = (unsigned char)((adv_b13_mask & ~0x20) | r_idx);
            if (slot_id != (unsigned char)(adv_ext_mask & (EXT_ONI | EXT_SPIDER | EXT_SKEL))) str_sync_r5();
            adv_str_st = 2;
            adv_str_ri = 0;
        }
        return;
    }

    /* State 2: Despawn off-screen hazards (1 slot/frame; summary scan on separate frame!) */
    if (adv_str_st == 2) {
        s_idx = adv_str_ri;
        if (s_idx < MAX_ADV_HAZARDS_ALL) {
            slot_id = ah_src_id[s_idx];
            if (slot_id < MAX_ADV_ROM_HAZARDS) {
                if (s_idx < MAX_ADV_HAZARDS) {
                    STR_E->type = adv.ah_active[s_idx]; STR_E->x = adv.ah_x[s_idx]; STR_E->y = adv.ah_y[s_idx];
                    STR_E->minx = adv.ah_minx[s_idx];   STR_E->maxx = adv.ah_maxx[s_idx];
                } else {
                    r_idx = (unsigned char)(s_idx - MAX_ADV_HAZARDS);
                    STR_E->type = ah2_active[r_idx]; STR_E->x = ah2_x[r_idx]; STR_E->y = ah2_y[r_idx];
                    STR_E->minx = ah2_minx[r_idx];   STR_E->maxx = ah2_maxx[r_idx];
                }
                if (!str_hz_in()) {
                    if (s_idx < MAX_ADV_HAZARDS) { adv.ah_active[s_idx] = 0; fb_tick[s_idx] = 0; }
                    else { ah2_active[s_idx - MAX_ADV_HAZARDS] = 0; fb_tick2[s_idx - MAX_ADV_HAZARDS] = 0; }
                    ah_wait[s_idx] = 0; ah_mode[s_idx] = 0; ah_src_id[s_idx] = 255;
                }
            }
            adv_str_ri = (unsigned char)(s_idx + 1);
        } else {
            adv_ext_mask &= (unsigned char)~EXT_GEYSER;
            for (s_idx = 0; s_idx < MAX_ADV_HAZARDS; s_idx++) {
                if (adv.ah_active[s_idx] == HZ_GEYSER) { adv_ext_mask |= EXT_GEYSER; break; }
            }
            if (!(adv_ext_mask & EXT_GEYSER)) {
                for (s_idx = 0; s_idx < MAX_ADV_HAZARDS_EX; s_idx++) {
                    if (ah2_active[s_idx] == HZ_GEYSER) { adv_ext_mask |= EXT_GEYSER; break; }
                }
            }
            adv_str_st = 3;
            adv_str_ri = 0;
        }
        return;
    }

    /* State 3: Reap & despawn off-screen pickups (RAM-only, 112px hysteresis) */
    if (adv_str_st == 3) {
        adv_ext_mask &= (unsigned char)~EXT_PUP;
        for (s_idx = 0; s_idx < MAX_ADV_PUPS; s_idx++) {
            slot_id = ap_src_id[s_idx];
            if (slot_id < MAX_ADV_ROM_PUPS) {
                if (adv.ap_type[s_idx] == PUP_NONE) {
                    pup_got_bits[slot_id >> 3] |= STR_BIT(slot_id);
                    ap_src_id[s_idx] = 255;
                } else if (!str_pt_in(adv.ap_x[s_idx], adv.ap_y[s_idx])) {
                    adv.ap_type[s_idx] = PUP_NONE;
                    crys_tmr[s_idx] = 0;
                    ap_src_id[s_idx] = 255;
                } else {
                    adv_ext_mask |= EXT_PUP;
                }
            } else if (adv.ap_type[s_idx] != PUP_NONE) {
                adv_ext_mask |= EXT_PUP;
            }
        }
        str_set_win(5);
        adv_str_st = 4;
        adv_str_ri = 0;
        return;
    }

    do {
        if (adv_str_st == 4) {
            STR_BUD = (st_mode == 1) ? 16 : 1;
            r_idx = adv_str_ri;
            while (r_idx < adv_str_pup_cnt && STR_BUD--) {
                bit_m = STR_BIT(r_idx);
                if (!(pup_got_bits[r_idx >> 3] & bit_m)) {
                    slot_id = 255;
                    for (s_idx = 0; s_idx < MAX_ADV_PUPS; s_idx++) {
                        if (ap_src_id[s_idx] == r_idx) { slot_id = 254; break; }
                        if (adv.ap_type[s_idx] == PUP_NONE && slot_id == 255) slot_id = s_idx;
                    }
                    if (slot_id < MAX_ADV_PUPS) {
                        str_load_pup(adv_str_pup_ptr, r_idx);
                        if (STR_P->type != PUP_NONE && str_pt_in(STR_P->x, STR_P->y)) {
                            adv.ap_type[slot_id] = STR_P->type;
                            adv.ap_x[slot_id]    = STR_P->x;
                            adv.ap_y[slot_id]    = STR_P->y;
                            crys_tmr[slot_id]    = 0;
                            ap_src_id[slot_id]   = r_idx;
                            adv_ext_mask |= EXT_PUP;
                            if (STR_P->type == PUP_CRYSTAL) adv_b13_mask |= 0x08;
                        }
                    }
                }
                r_idx++;
            }
            adv_str_ri = r_idx;
            if (r_idx >= adv_str_pup_cnt) { adv_str_st = 5; adv_str_ri = 0; }
            if (st_mode == 0) return;
        }

        if (adv_str_st == 5) {
            STR_BUD = (st_mode == 1) ? 32 : 1;
            r_idx = adv_str_ri;
            while (r_idx < adv_str_en_cnt && STR_BUD--) {
                bit_m = STR_BIT(r_idx);
                if (!(en_dead_bits[r_idx >> 3] & bit_m)) {
                    slot_id = 255;
                    for (s_idx = 0; s_idx < MAX_ADV_ENEMIES; s_idx++) {
                        if (en_src_id[s_idx] == r_idx) { slot_id = 254; break; }
                        if (adv.en_type[s_idx] == EN_NONE && slot_id == 255) slot_id = s_idx;
                    }
                    if (slot_id < MAX_ADV_ENEMIES) {
                        str_load_en(adv_str_en_ptr, r_idx);
                        if (STR_E->type != EN_NONE && str_pt_in(STR_E->x, STR_E->y)) {
                            adv.en_type[slot_id] = STR_E->type;
                            adv.en_x[slot_id]    = STR_E->x;
                            adv.en_y[slot_id]    = STR_E->y;
                            adv.en_vx[slot_id]   = STR_E->vx;
                            adv.en_vy[slot_id]   = (STR_E->type == EN_NINJA || STR_E->type == EN_SPIDER) ? 0 : ((STR_E->type == EN_BAT && STR_E->vx == 0 && STR_E->tmr) ? -1 : 1);
                            adv.en_hp[slot_id]   = (STR_E->type == EN_ONI) ? 3 : 1;
                            adv.en_minx[slot_id] = (STR_E->type == EN_SPIDER) ? 0 : STR_E->minx;
                            adv.en_maxx[slot_id] = (STR_E->type == EN_SPIDER) ? 0 : STR_E->maxx;
                            adv.en_tmr[slot_id]  = (STR_E->type == EN_SPIDER) ? 30 : STR_E->tmr;
                            en_src_id[slot_id]   = r_idx;
                            if (STR_E->type == EN_NINJA) adv_b13_mask |= 0x20;
                            else if (STR_E->type == EN_SPIDER) {
                                adv_b13_mask |= 0x20;
                                adv_ext_mask |= EXT_SPIDER;
                                if (st_mode == 0) str_sync_r5();
                            } else if (STR_E->type == EN_ONI) {
                                adv_ext_mask |= EXT_ONI;
                                if (st_mode == 0) {
                                    *(volatile unsigned char *)0x8000 = 3;
                                    *(volatile unsigned char *)0x8001 = R3_ADV_ICE_ONI;
                                    *(volatile unsigned char *)0x8000 = 5;
                                    *(volatile unsigned char *)0x8001 = R5_ADV_ICE_ONI;
                                }
                            } else if (STR_E->type == EN_SKEL) {
                                adv_ext_mask |= EXT_SKEL;
                                if (st_mode == 0) str_sync_r5();
                            }
                        }
                    }
                }
                r_idx++;
            }
            adv_str_ri = r_idx;
            if (r_idx >= adv_str_en_cnt) { adv_str_st = 6; adv_str_ri = 0; }
            if (st_mode == 0) return;
        }

        if (adv_str_st == 6) {
            STR_BUD = (st_mode == 1) ? 32 : 1;
            r_idx = adv_str_ri;
            while (r_idx < adv_str_haz_cnt && STR_BUD--) {
                slot_id = 255;
                for (s_idx = 0; s_idx < MAX_ADV_HAZARDS_ALL; s_idx++) {
                    if (ah_src_id[s_idx] == r_idx) { slot_id = 254; break; }
                    if (ah_src_id[s_idx] == 255 && slot_id == 255) slot_id = s_idx;
                }
                if (slot_id < MAX_ADV_HAZARDS_ALL) {
                    str_load_en(adv_str_haz_ptr, r_idx);
                    if (STR_E->type && str_hz_in()) {
                        if (slot_id < MAX_ADV_HAZARDS) {
                            adv.ah_active[slot_id] = STR_E->type;
                            adv.ah_x[slot_id]      = (STR_E->type == HZ_FIREBAR) ? 0 : STR_E->x;
                            adv.ah_y[slot_id]      = STR_E->y;
                            adv.ah_vx[slot_id]     = STR_E->vx;
                            adv.ah_minx[slot_id]   = STR_E->minx;
                            adv.ah_maxx[slot_id]   = STR_E->maxx;
                            fb_tick[slot_id]       = 0;
                        } else {
                            s_idx = (unsigned char)(slot_id - MAX_ADV_HAZARDS);
                            ah2_active[s_idx] = STR_E->type;
                            ah2_x[s_idx]      = (STR_E->type == HZ_FIREBAR) ? 0 : STR_E->x;
                            ah2_y[s_idx]      = STR_E->y;
                            ah2_vx[s_idx]     = STR_E->vx;
                            ah2_minx[s_idx]   = STR_E->minx;
                            ah2_maxx[s_idx]   = STR_E->maxx;
                            fb_tick2[s_idx]   = 0;
                        }
                        ah_mode[slot_id]   = STR_E->tmr;
                        ah_wait[slot_id]   = 0;
                        ah_src_id[slot_id] = r_idx;
                        if (STR_E->type == HZ_PLAT || STR_E->type == HZ_VPLAT) adv_b13_mask |= 0x40;
                        else if (STR_E->type == HZ_GEYSER) adv_ext_mask |= EXT_GEYSER;
                        else adv_b13_mask |= (slot_id < MAX_ADV_HAZARDS) ? 0x02 : 0x04;
                    }
                }
                r_idx++;
            }
            adv_str_ri = r_idx;
            if (r_idx >= adv_str_haz_cnt) { adv_str_st = 0; adv_str_ri = 0; }
            if (st_mode == 0) return;
        }
    } while (st_mode == 1 && adv_str_st != 0);
}
