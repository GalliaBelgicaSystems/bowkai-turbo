#include "game.h"

/* Bank 12: Adventure JSON Custom Stamp & Horizon Scenery Overlay Stream.
   Runs once per stage load inside adv_decode_rle_fixed (with PPU off).
   Uses file-scope scratch in regular BSS ($0750+, 0 ADV_BSS bytes) so the
   per-tile inner loop has zero C-stack overhead. */

#define ADV_OV_STAMPS
#include "adv_overrides.h"

extern unsigned char brk_active;
extern signed char   brk_vy[MAX_BRK_DEBRIS];
extern unsigned char adv_b13_mask;

static unsigned char b12_i, b12_op, b12_px, b12_py, b12_fl, b12_t0, b12_t1;
static unsigned char b12_tall, b12_sh;
static unsigned int  b12_off, b12_cnt, b12_idx, b12_stride;
static unsigned char b12_c, b12_rw, b12_lim, b12_dx, b12_dy, b12_sr, b12_aq, b12_q;
static unsigned char *b12_rp, *b12_rp_up, *b12_rp_dn, *b12_ap;

static const unsigned char b12_qinv[4] = { 0xFC, 0xF3, 0xCF, 0x3F };
static const unsigned char b12_qval[16] = {
    0x00, 0x00, 0x00, 0x00,
    0x01, 0x04, 0x10, 0x40,
    0x02, 0x08, 0x20, 0x80,
    0x03, 0x0C, 0x30, 0xC0
};

#define B12_IS_ICE_GND(x) (((x) >= 0x60 && (x) <= 0x67) || (x) == TILE_ICE)
#define B12_SET_ROW_AP(rw) do { \
    b12_sr = (unsigned char)((rw) + ARENA_ROW_OFF); \
    if (b12_tall) { while (b12_sr >= 30) b12_sr = (unsigned char)(b12_sr - 30); } \
    b12_aq = (unsigned char)(b12_sr & 2); \
    b12_ap = adv_attrs + (((unsigned int)(b12_sr >> 2) & 7) << 6); \
} while (0)
#define B12_PUT_AP(col, pal4) do { \
    b12_q = (unsigned char)(b12_aq | (((col) & 2) >> 1)); \
    b12_dx = (unsigned char)((col) >> 2); \
    b12_ap[b12_dx] = (unsigned char)((b12_ap[b12_dx] & b12_qinv[b12_q]) | b12_qval[(pal4) | b12_q]); \
} while (0)

static void __fastcall__ b12_set_attr_rc(unsigned char r, unsigned char c, unsigned char pal4) {
    unsigned char sr = (unsigned char)(r + ARENA_ROW_OFF);
    unsigned char q;
    if (b12_tall) {
        while (sr >= 30) sr = (unsigned char)(sr - 30);
        q = (unsigned char)((sr & 2) | ((c & 2) >> 1));
        if (adv.cols > 64) b12_idx = (((unsigned int)(sr >> 2) & 7) << 6) | (c >> 2);
        else b12_idx = (((unsigned int)(sr >> 2) & 7) << 3) | ((c & 31) >> 2) | ((c & 32) ? 64 : 0);
    } else {
        q = (unsigned char)((sr & 2) | ((c & 2) >> 1));
        b12_idx = (((unsigned int)sr >> 2) << 6) | (c >> 2);
    }
    adv_attrs[b12_idx] = (unsigned char)((adv_attrs[b12_idx] & b12_qinv[q]) | b12_qval[pal4 | q]);
}

static void __fastcall__ adv_cst_put_b12(unsigned char tid) {
    if (b12_px >= adv.cols || b12_py >= adv.rows) return;
    b12_idx = ADV_ROW_OFF(b12_py, adv.rows, adv.cols) + b12_px;
    if (!(b12_fl & 0x80) && arena_map[b12_idx] != TILE_EMPTY) return;
    arena_map[b12_idx] = tid;
    b12_set_attr_rc(b12_py, b12_px, (unsigned char)((b12_fl & 3) << 2));
}

static unsigned char b12_rect_clear(unsigned char r0, unsigned char c0, unsigned char w, unsigned char h) {
    unsigned char *p;
    if (r0 < 2 || (unsigned int)r0 + h >= adv.rows || c0 < 2 || (unsigned int)c0 + w >= adv.cols) return 0;
    p = arena_map + ADV_ROW_OFF(r0, adv.rows, adv.cols) + c0;
    for (b12_dy = 0; b12_dy < h; b12_dy++) {
        for (b12_dx = 0; b12_dx < w; b12_dx++) {
            if (p[b12_dx] != TILE_EMPTY) return 0;
        }
        p += b12_stride;
    }
    return 1;
}

static const unsigned char b12_fuji_cells[] = {
    3,0,201, 4,0,202,
    3,1,203, 4,1,204, 5,1,205,
    2,2,206, 3,2,207, 4,2,208, 5,2,209,
    0,3,210, 1,3,211, 2,3,212, 3,3,213, 4,3,214, 5,3,215, 6,3,216, 7,3,217,
    0,4,218, 1,4,219, 2,4,220, 3,4,221, 4,4,221, 5,4,219, 6,4,222, 7,4,223,
    0,5,224, 1,5,225, 2,5,225, 3,5,225, 4,5,225, 5,5,225, 6,5,225, 7,5,226,
    0,6,225, 1,6,225, 2,6,225, 3,6,225, 4,6,225, 5,6,225, 6,6,225, 7,6,225,
    0,7,225, 1,7,225, 2,7,225, 3,7,225, 4,7,225, 5,7,225, 6,7,225, 7,7,225,
    255
};

static const unsigned char b12_tree_cells[] = {
    0,0,149, 1,0,150, 2,0,151, 3,0,152,
    0,1,153, 1,1,154, 2,1,155, 3,1,156,
    0,2,157, 1,2,158, 2,2,159, 3,2,160,
    1,3,161, 2,3,162,
    255
};

static const unsigned char b12_torii_cells[] = {
    0,0,163, 1,0,164, 2,0,165,
    0,1,166, 2,1,167,
    0,2,168, 2,2,169,
    255
};

static void b12_stamp_tbl(const unsigned char *tbl, unsigned char r0, unsigned char c0, unsigned char pal) {
    b12_fl = pal;
    while (*tbl != 255) {
        b12_px = (unsigned char)(c0 + tbl[0]);
        b12_py = (unsigned char)(r0 + tbl[1]);
        adv_cst_put_b12(tbl[2]);
        tbl += 3;
    }
}

static const unsigned char b12_cls[32] = {
    0, 0, 0, 0, 0, 0, 0, 0,  0, 0, 0, 7, 7, 8, 8, 8, /* 0x00..0x0F: 0x0B/C=spike_lr(7), 0x0D/E/F=celeste(8) */
    1, 2, 2, 3, 5, 6, 2, 8,  4, 1, 2, 1, 2, 1, 2, 6  /* 0x10..0x1F: top(1), fill(2), bridge(3), crack(4), spkU(5), spkD/icicle(6), portal(8) */
};

static void adv_paint_para_tall_b12(unsigned char rows, unsigned char cols);

static void b12_stamp_torii_chk(unsigned int cx_px, unsigned int cy_px, unsigned char rows, unsigned char cols);

/* Procedural Custom-Biome Auto-Skinner (Bank 48/50/51/52/53/58/59):
   Fast row-pointer pass skinning RLE terrain with custom ground/masonry/one-way platforms/
   breakable blocks/spikes, auto-placing 45-deg slopes (0x8D '/' & 0x8E '\'), and (when
   flags & 2) stamping scenery + Torii checkpoint gates.
   When (flags & 4), applies Bank 58/59 japan_simple / japan_simple_spider rules:
   Pal 2 cobblestone (#/%) + wooden bridge (-), Pal 0 steel spikes, Pal 2 slopes,
   and Sakura Cherry Tree-only Pass 3 scenery. */
static void adv_skin_ice_b12(unsigned char flags) {
    unsigned char t, lt, rt, cls, pal, lpal, cols = adv.cols, rows = adv.rows;
    unsigned char do_scenery = (unsigned char)(flags & 2);
    unsigned char is_simple = (unsigned char)(flags & 4);
    unsigned char is_ice = (unsigned char)(adv_custom_chr & 4);
    unsigned char is_hell = (unsigned char)(adv_custom_chr & 8);
    unsigned char is_para = (unsigned char)(adv_custom_chr & 16);
    /* Preserve giant BG boss chambers (Stage 7 Gashadokuro & Stage 8 Yamata-no-Orochi) */
    unsigned char skin_cols = (!adv.has_portal && (adv.stage == 6 || adv.stage == 7) && adv.boss_col < cols)
                              ? adv.boss_col : cols;
    unsigned char r_top_min = rows, r_top_max = 0;
    b12_tall = (rows > 26);
    b12_stride = b12_tall ? ((cols > 96) ? 128U : ((cols > 64) ? 96U : 64U)) : 256U;

    /* Pass 1: Convert base tiles to custom bank tiles + 4-role biome palettes */
    adv_b13_mask = 0;
    b12_rp = arena_map;
    for (b12_rw = 0; b12_rw < rows; b12_rw++) {
        unsigned char odd_sr = (unsigned char)((b12_rw + ARENA_ROW_OFF) & 1);
        unsigned char f0 = ((b12_rw & 3) == 3) ? 0x66 : ((b12_rw & 1) ? 0x65 : 0x64);
        unsigned char f1 = ((b12_rw & 3) == 3) ? 0x66 : ((b12_rw & 1) ? 0x64 : 0x65);
        b12_rp_up = b12_rp - b12_stride;
        b12_rp_dn = b12_rp + b12_stride;
        B12_SET_ROW_AP(b12_rw);
        lpal = 0xFF;
        lt = TILE_STONE;
        for (b12_c = 0; b12_c < skin_cols; b12_c++) {
            t = b12_rp[b12_c];
            if (!t) { lt = 0; lpal = 0xFF; continue; }
            if (t < 32) {
                cls = b12_cls[t];
                if (cls == 2) {
                    if (is_simple) {
                        unsigned char up = (b12_rw > 0) ? b12_rp_up[b12_c] : 0;
                        if (up == 0x60 || up == 0x61) {
                            b12_rp[b12_c] = (b12_c & 1) ? 0x63 : 0x62;
                        } else {
                            b12_rp[b12_c] = (b12_c & 1) ? 0x61 : 0x60;
                        }
                        lt = 0x60;
                        pal = 8;
                    } else if (is_ice || is_hell || is_para) {
                        /* 16x16 crystal ice (B51), magma obsidian (B52), or gilded white marble (B53), Pal 1 */
                        b12_rp[b12_c] = (b12_rw & 1) ? ((b12_c & 1) ? 0x67 : 0x66)
                                                     : ((b12_c & 1) ? 0x65 : 0x64);
                        lt = 0x64;
                        pal = 4;
                        if (b12_c & 1) {
                            if (lpal == 4) continue;
                        } else if (odd_sr && b12_rw > 0) {
                            rt = b12_rp_up[b12_c];
                            if (rt >= 0x60 && rt <= 0x67) { lpal = 4; continue; }
                        }
                    } else {
                        b12_rp[b12_c] = (b12_c & 1) ? f1 : f0;
                        lt = 0x64;
                        pal = 8;
                        if (b12_c & 1) {
                            if (lpal == 8) continue;
                        } else if (odd_sr && b12_rw > 0) {
                            rt = b12_rp_up[b12_c];
                            if (rt >= 0x64 && rt <= 0x66) { lpal = 8; continue; }
                        }
                    }
                } else if (cls == 1) {
                    if (b12_rw < r_top_min) r_top_min = b12_rw;
                    if (b12_rw > r_top_max) r_top_max = b12_rw;
                    if (is_simple) {
                        b12_rp[b12_c] = (b12_c & 1) ? 0x61 : 0x60;
                        lt = 0x60;
                        pal = 8;
                    } else {
                        rt = (b12_c + 1 < skin_cols) ? b12_rp[b12_c + 1] : TILE_STONE;
                        if (!lt && rt)      b12_rp[b12_c] = 0x62;
                        else if (!rt && lt) b12_rp[b12_c] = 0x63;
                        else                b12_rp[b12_c] = (b12_c & 1) ? 0x61 : 0x60;
                        lt = 0x60;
                        pal = 4;
                    }
                } else if (cls == 3) {
                    rt = (b12_c + 1 < skin_cols) ? b12_rp[b12_c + 1] : 0;
                    if (lt < 0x6D || lt > 0x70) {
                        b12_t0 = 0; /* left rounded end */
                    } else if (rt != TILE_BRIDGE) {
                        b12_t0 = 3; /* right rounded end */
                    } else {
                        b12_t0 = (b12_c & 1) ? 2 : 1; /* smooth middle */
                    }
                    b12_rp[b12_c] = (unsigned char)(0x6D + b12_t0);
                    lt = b12_rp[b12_c];
                    pal = is_ice ? 12 : (is_simple ? 8 : (is_para ? 4 : 0));
                    if (!is_simple && (unsigned char)(b12_rw + 1) < rows && !b12_rp_dn[b12_c]) {
                        if ((!is_ice && !is_hell && !is_para) || !odd_sr || (unsigned char)(b12_rw + 2) >= rows || !*(b12_rp_dn + b12_stride + b12_c)) {
                            b12_rp_dn[b12_c] = (unsigned char)(0xAE + b12_t0);
                            b12_set_attr_rc((unsigned char)(b12_rw + 1), b12_c, pal);
                        }
                    }
                } else if (cls == 4) {
                    b12_rp[b12_c] = (b12_rw & 1) ? ((b12_c & 1) ? 0x6C : 0x6B)
                                                 : ((b12_c & 1) ? 0x6A : 0x69);
                    lt = 0x69;
                    pal = is_ice ? 12 : (is_hell ? 0 : (is_para ? 4 : 8));
                } else if (cls == 5) {
                    if (is_hell && b12_rw == (unsigned char)(rows - 1)) {
                        /* Pit-bottom spikes in Hell Biome become actual lethal Boiling Molten Lava hazards (0x83..0x84, Pal 3)! */
                        b12_rp[b12_c] = (b12_c & 1) ? 0x84 : 0x83;
                        lt = 0x83;
                        pal = 12;
                    } else if (is_para && (b12_rw == (unsigned char)(rows - 1) ||
                               (b12_c > 0 && (b12_rp[b12_c - 1] == 0x83 || b12_rp[b12_c - 1] == 0x84)) ||
                               (b12_c + 1 < skin_cols && b12_rp[b12_c + 1] == TILE_SPIKE_UP))) {
                        /* Pit-bottom & multi-tile floor hazard troughs in Heaven/Paradise become animated Boiling Liquid Gold Lava (0x83..0x84, Pal 1)! */
                        b12_rp[b12_c] = (b12_c & 1) ? 0x84 : 0x83;
                        lt = 0x83;
                        pal = 4;
                    } else {
                        b12_rp[b12_c] = 0x8B;
                        lt = 0x8B;
                        pal = is_simple ? 0 : 4;
                    }
                } else if (cls == 6) {
                    b12_rp[b12_c] = 0x8C;
                    adv_b13_mask |= 0x80;
                    lt = 0x8C;
                    pal = is_simple ? 0 : 4;
                } else if (cls == 7) {
                    lt = t;
                    pal = is_simple ? 0 : 4;
                } else if (cls == 8) {
                    if (t != TILE_PORTAL) adv_b13_mask |= 1;
                    lt = t;
                    if ((is_simple || ((is_ice || is_hell || is_para) && !b12_tall)) && t == TILE_PORTAL) {
                        if (!adv.boss_x) {
                            adv.boss_x = (unsigned int)b12_c << 3;
                            adv.boss_y = ((unsigned int)b12_rw << 3) + ARENA_Y_TOP;
                        }
                        pal = (is_hell || is_para) ? 4 : 0; /* Seamless backdrop behind 4-sprite OAM spinning vortex! */
                    } else if ((is_simple || is_ice || is_hell || is_para) && t == TILE_SPRING) {
                        if (is_ice && (unsigned char)(b12_rw + 1) < rows && !b12_rp_dn[b12_c]) {
                            /* Wall-mounted spring (air below): rotate to face away from adjacent solid wall! */
                            rt = (b12_c + 1 < skin_cols) ? b12_rp[b12_c + 1] : 0;
                            if ((rt < 32 && (b12_cls[rt] == 1 || b12_cls[rt] == 2)) || (rt >= 0x60 && rt <= 0x68)) {
                                b12_rp[b12_c] = 0xB2; /* left-facing kickback bumper spring */
                                lt = 0xB2;
                            } else if (lt == 0x60 || lt == 0x64) {
                                b12_rp[b12_c] = 0xB3; /* right-facing kickback bumper spring */
                                lt = 0xB3;
                            }
                        }
                        pal = is_para ? 8 : 12; /* Pal 2 Golden Springboard in Paradise; Pal 3 in Simple/Ice/Hell */
                    } else if (is_para) {
                        pal = 4; /* Pal 1: Golden-White Crystal Ice, Cloud-Gold Crumble & Portal (ZERO terrain bleeds!) */
                    } else if (is_ice || is_hell) {
                        pal = (t == TILE_CRUMBLE) ? 12 : ((t == TILE_ICE || (is_hell && t == TILE_PORTAL)) ? 4 : 0);
                    } else {
                        pal = (is_simple && t == TILE_CRUMBLE) ? 8 : 0;
                    }
                } else {
                    b12_rp[b12_c] = TILE_EMPTY;
                    lt = 0;
                    lpal = 0xFF;
                    continue;
                }
                if (!(b12_c & 1) || pal != lpal) {
                    B12_PUT_AP(b12_c, pal);
                    lpal = pal;
                }
            } else if (t < 0x60 || (t >= 0x80 && t < 0xAE)) {
                b12_rp[b12_c] = TILE_EMPTY;
                lt = 0;
                lpal = 0xFF;
            } else {
                lt = t;
            }
        }
        b12_rp = b12_rp_dn;
    }

    /* Pass 2: Auto-place 45-degree slopes (0x8D '/' & 0x8E '\') on clean 1-tile steps */
    b12_lim = (cols > 6) ? (unsigned char)(cols - 6) : 0;
    if (adv.has_portal) {
        if (cols > 16) b12_lim = (unsigned char)(cols - 16);
    } else if (adv.boss_col > 6 && (unsigned char)(adv.boss_col - 2) < b12_lim) {
        b12_lim = (unsigned char)(adv.boss_col - 2);
    }
    if (r_top_min <= r_top_max) {
        unsigned char r_start = (r_top_min > 3) ? (unsigned char)(r_top_min - 1) : 3;
        unsigned char r_end = (r_top_max < rows - 2) ? r_top_max : (unsigned char)(rows - 2);
        if (b12_tall && !adv.has_portal && r_start < 16) r_start = 16;
        b12_rp = arena_map + ADV_ROW_OFF(r_start, rows, cols);
        for (b12_rw = r_start; b12_rw < r_end; b12_rw++) {
            b12_rp_up = b12_rp - b12_stride;
            b12_rp_dn = b12_rp + b12_stride;
            B12_SET_ROW_AP(b12_rw);
            for (b12_c = 6; b12_c < b12_lim; b12_c++) {
                t = b12_rp_dn[b12_c];
                if ((t & 0xFC) != 0x60) continue;
                if (b12_rp[b12_c] || b12_rp_up[b12_c]) continue;
                rt = b12_rp[b12_c + 1];
                lt = b12_rp[b12_c - 1];
                if (!lt && B12_IS_ICE_GND(rt) && !b12_rp_up[b12_c + 1]) {
                    b12_rp[b12_c] = 0x8D; /* upward_slope '/' */
                    B12_PUT_AP(b12_c, is_simple ? 8 : 4);
                } else if (!rt && B12_IS_ICE_GND(lt) && !b12_rp_up[b12_c - 1]) {
                    b12_rp[b12_c] = 0x8E; /* downward_slope '\' */
                    B12_PUT_AP(b12_c, is_simple ? 8 : 4);
                }
            }
            b12_rp = b12_rp_dn;
        }
    }

    /* Pass 3: 2x2 attribute-aligned scenery (grounded Fuji/volcano, distant mountains,
       pagodas, trees, cabins, Torii; sky clouds are OAM parallax!). Skipped when
       do_scenery == 0 (hand-crafted levels with clean sky / manual bg_stamps). */
    if (do_scenery && !((is_ice || is_hell || is_para) && !b12_tall)) {
    if (!b12_tall && !is_simple) {
        unsigned char c_end = (b12_lim > 12) ? (unsigned char)(b12_lim - 12) : 0;
        if (c_end > 224) c_end = 224;
        for (b12_c = 10; b12_c < c_end; b12_c = (unsigned char)(b12_c + 20)) {
            if (((b12_c >> 4) & 3) == 1 && b12_rect_clear(14, b12_c, 8, 8)) {
                b12_stamp_tbl(b12_fuji_cells, 14, b12_c, 0);
            } else if (rows > 22 &&
                       B12_IS_ICE_GND(arena_map[ADV_ROW_OFF(22, rows, cols) + b12_c]) &&
                       B12_IS_ICE_GND(arena_map[ADV_ROW_OFF(22, rows, cols) + b12_c + 2]) &&
                       b12_rect_clear(20, b12_c, 4, 2)) {
                /* Distant snowy/volcanic mountain range along horizon (0xF0/0xF1 peaks + 0xE1 fill) */
                b12_fl = 2;
                b12_px = b12_c; b12_py = 20; adv_cst_put_b12(0xF0);
                b12_px++; adv_cst_put_b12(0xF1);
                b12_px++; adv_cst_put_b12(0xEF);
                b12_px = b12_c; b12_py = 21; adv_cst_put_b12(0xE1);
                b12_px++; adv_cst_put_b12(0xE1);
                b12_px++; adv_cst_put_b12(0xE1);
            }
        }
    }
    if (!is_para && r_top_min <= r_top_max) {
        unsigned char c_end = (b12_lim > 8) ? (unsigned char)(b12_lim - 8) : 0;
        unsigned char r_s3 = (r_top_min >= 7) ? (unsigned char)(r_top_min | 1) : 7;
        unsigned char r_end = (r_top_max + 1 < rows - 2) ? (unsigned char)(r_top_max + 1) : (unsigned char)(rows - 2);
        unsigned char c_step = b12_tall ? 16 : 20;
        if (c_end > 230) c_end = 230;
        for (b12_c = 12; b12_c < c_end; b12_c = (unsigned char)(b12_c + c_step)) {
            unsigned char c2 = (unsigned char)(b12_c & 0xFE);
            unsigned char kind = (unsigned char)((c2 >> 3) & 3);
            b12_rp = arena_map + ADV_ROW_OFF(r_s3, rows, cols);
            for (b12_rw = r_s3; b12_rw < r_end; b12_rw = (unsigned char)(b12_rw + 2)) {
                if (B12_IS_ICE_GND(b12_rp[c2]) &&
                    B12_IS_ICE_GND(b12_rp[c2 + 1]) &&
                    B12_IS_ICE_GND(b12_rp[c2 + 2]) &&
                    B12_IS_ICE_GND(b12_rp[c2 + 3])) {
                    if (is_simple) {
                        if ((kind == 0 || kind == 2) && b12_rect_clear((unsigned char)(b12_rw - 4), c2, 4, 4)) {
                            b12_stamp_tbl(b12_tree_cells, (unsigned char)(b12_rw - 4), c2, 3);
                            break;
                        }
                    } else if (is_ice || is_hell) {
                        /* Tall Ice (Pal 0) or Tall Hell (Pal 1): Sakura/Fire Tree, Snow/Burning Pagoda+Village, Snow Alps/Volcanoes */
                        unsigned char spal = is_hell ? 1 : 0;
                        if (kind == 0 && b12_rect_clear((unsigned char)(b12_rw - 4), c2, 4, 4)) {
                            b12_stamp_tbl(b12_tree_cells, (unsigned char)(b12_rw - 4), c2, spal);
                            break;
                        } else if ((kind == 1 || kind == 2) && b12_rect_clear((unsigned char)(b12_rw - 2), c2, 4, 2)) {
                            b12_fl = spal;
                            b12_px = (unsigned char)(c2 + 1); b12_py = (unsigned char)(b12_rw - 2); adv_cst_put_b12(0xFE);
                            b12_px = c2; b12_py = (unsigned char)(b12_rw - 1); adv_cst_put_b12(0xEC);
                            b12_px++; adv_cst_put_b12(0xFF);
                            b12_px++; adv_cst_put_b12(0xEE);
                            b12_px++; adv_cst_put_b12(0xED);
                            break;
                        } else if (b12_rect_clear((unsigned char)(b12_rw - 2), c2, 4, 2)) {
                            b12_fl = spal;
                            b12_px = c2; b12_py = (unsigned char)(b12_rw - 1); adv_cst_put_b12(0xFC);
                            b12_px++; adv_cst_put_b12(0xFA);
                            b12_px++; adv_cst_put_b12(0xFB);
                            b12_px++; adv_cst_put_b12(0xFD);
                            break;
                        }
                    } else if (kind == 0 && b12_rect_clear((unsigned char)(b12_rw - 4), c2, 4, 4)) {
                        b12_stamp_tbl(b12_tree_cells, (unsigned char)(b12_rw - 4), c2, 3);
                        break;
                    } else if (kind == 1 && b12_rect_clear((unsigned char)(b12_rw - 2), c2, 4, 2)) {
                        /* Distant pagoda + torii silhouette (reserve big_torii strictly for checkpoints!) */
                        b12_fl = 3;
                        b12_px = c2; b12_py = (unsigned char)(b12_rw - 1); adv_cst_put_b12(0xEE);
                        b12_px++; adv_cst_put_b12(0xEB);
                        b12_px++; adv_cst_put_b12(0xED);
                        break;
                    } else if (kind == 2 && b12_rect_clear((unsigned char)(b12_rw - 2), c2, 4, 2)) {
                        /* Distant pagoda + snow tree + cabin vignette */
                        b12_fl = 3;
                        b12_px = c2; b12_py = (unsigned char)(b12_rw - 1); adv_cst_put_b12(0xED);
                        b12_px++; adv_cst_put_b12(0xEE); /* pagoda */
                        b12_px++; adv_cst_put_b12(0xEC); /* snow cabin */
                        break;
                    } else if (b12_rect_clear((unsigned char)(b12_rw - 2), c2, 4, 2)) {
                        /* Distant snow mountain peak + torii silhouette */
                        b12_fl = 2;
                        b12_px = c2; b12_py = (unsigned char)(b12_rw - 1); adv_cst_put_b12(0xF0);
                        b12_px++; adv_cst_put_b12(0xF1);
                        b12_px++; b12_fl = 3; adv_cst_put_b12(0xEB);
                        break;
                    }
                }
                b12_rp += (b12_stride << 1);
            }
        }
    }
    }

    /* Pass 4: Stamp Torii Checkpoint gates at chk1, chk2, chk3 (with blinking lantern cell at center-base) */
    b12_stamp_torii_chk(adv.chk_x, adv.chk_y, rows, cols);
    b12_stamp_torii_chk(adv.chk2_x, adv.chk2_y, rows, cols);
    b12_stamp_torii_chk(adv_chk3_x, adv_chk3_y, rows, cols);

    /* Pass 5: Lush Multi-Deck Tall Heaven / Paradise Scenery (Stages 10-12, after Torii checkpoints!) */
    if (is_para && b12_tall && do_scenery) {
        adv_paint_para_tall_b12(rows, cols);
    }
}

static const unsigned char b12_tbl_pal8[] = {
    2,0,0xD1, 3,0,0xD2, 4,0,0xD3,
    0,1,0xD4, 1,1,0xD5, 2,1,0xD6, 3,1,0xD7, 4,1,0xD8, 5,1,0xD9, 6,1,0xDA, 7,1,0xDB,
    0,2,0xEC, 1,2,0xFF, 2,2,0xFF, 3,2,0xDC, 4,2,0xFF, 5,2,0xFF, 6,2,0xEC, 7,2,0xEE, 255
};
static const unsigned char b12_tbl_pal6[] = {
    1,0,0xD1, 2,0,0xD2, 3,0,0xD3,
    0,1,0xD5, 1,1,0xD6, 2,1,0xD7, 3,1,0xD8, 4,1,0xD9, 5,1,0xDB,
    0,2,0xEC, 1,2,0xFF, 2,2,0xDC, 3,2,0xFF, 4,2,0xEC, 5,2,0xEE, 255
};
static const unsigned char b12_tbl_pal4[] = {
    1,0,0xFE,
    0,1,0xEC, 1,1,0xFF, 2,1,0xEE, 3,1,0xEC, 255
};
static const unsigned char b12_tbl_rays[] = {
    0,1,0xE9, 1,1,0xEA, 1,0,0xE9, 2,0,0xEA, 255
};
static const unsigned char b12_tbl_eden4[] = {
    0,0,0xF2, 1,0,0xF3, 2,0,0xF2, 3,0,0xF3,
    0,1,0xF4, 1,1,0xF5, 2,1,0xF4, 3,1,0xF5, 255
};
static const unsigned char b12_tbl_eden2[] = {
    0,0,0xF2, 1,0,0xF3, 0,1,0xF4, 1,1,0xF5, 255
};
static const unsigned char b12_tbl_mtn6[] = {
    1,0,0xFA, 2,0,0xFB, 4,0,0xFA,
    0,1,0xFC, 1,1,0xDD, 2,1,0xDD, 3,1,0xFC, 4,1,0xDD, 5,1,0xFD, 255
};
static const unsigned char b12_tbl_mtn4[] = {
    1,0,0xFA, 2,0,0xFB,
    0,1,0xFC, 1,1,0xDD, 2,1,0xDD, 3,1,0xFD, 255
};
static const unsigned char b12_tbl_cld6[] = {
    0,0,0xE3, 1,0,0xE4, 2,0,0xE4, 3,0,0xE4, 4,0,0xE4, 5,0,0xE5,
    0,1,0xE6, 1,1,0xE7, 2,1,0xE7, 3,1,0xE7, 4,1,0xE7, 5,1,0xE8, 255
};
static const unsigned char b12_tbl_cld2[] = {
    0,0,0xE3, 1,0,0xE4, 2,0,0xE4, 3,0,0xE5,
    0,1,0xE6, 1,1,0xE7, 2,1,0xE7, 3,1,0xE8, 255
};
static const unsigned char b12_tbl_rbow6[] = {
    0,0,0xC9, 1,0,0xCA, 2,0,0xCB, 3,0,0xCC, 4,0,0xCD, 5,0,0xCE,
    0,1,0xCF, 5,1,0xD0, 255
};
static const unsigned char b12_tbl_isle[] = {
    0,0,0xEB, 1,0,0xEB, 2,0,0xED, 3,0,0xEB, 255
};

static unsigned char b12_pr, b12_pc, b12_pp, b12_pp3;

static void b12_p_stamp(const unsigned char *tbl) {
    unsigned char rr, cc, p;
    while (*tbl != 255) {
        cc = (unsigned char)(b12_pc + tbl[0]);
        rr = (unsigned char)(b12_pr + tbl[1]);
        b12_idx = ADV_ROW_OFF(rr, adv.rows, adv.cols) + cc;
        if (arena_map[b12_idx] == TILE_EMPTY) {
            arena_map[b12_idx] = tbl[2];
            p = (tbl[1] == 3) ? b12_pp3 : b12_pp;
            if (p != 0xFF) b12_set_attr_rc(rr, cc, p);
        }
        tbl += 3;
    }
}

static unsigned char b12_p_rect(unsigned char r0, unsigned char c0, unsigned char whp) {
    unsigned char *p;
    unsigned char t, w = (unsigned char)(whp >> 4), h = (unsigned char)((whp >> 1) & 7), p1_ok = (unsigned char)(whp & 1);
    if (r0 < 2 || (unsigned int)r0 + h >= adv.rows || c0 < 2 || (unsigned int)c0 + w >= adv.cols) return 0;
    p = arena_map + ADV_ROW_OFF(r0, adv.rows, adv.cols) + c0;
    for (b12_dy = 0; b12_dy < h; b12_dy++) {
        for (b12_dx = 0; b12_dx < w; b12_dx++) {
            t = p[b12_dx];
            if (t == TILE_EMPTY) continue;
            if (!p1_ok) return 0;
            if ((t >= 0x95 && t <= 0xA9) || (t >= 0xE3 && t <= 0xE8) ||
                t == 0xEB || t == 0xED || (t >= 0xF2 && t <= 0xF5) ||
                (t >= 0x8F && t <= 0x92) || t == TILE_SPRING) return 0;
        }
        p += b12_stride;
    }
    return 1;
}

static unsigned char b12_p_wrap(unsigned char r0, unsigned char c0, unsigned char whp) {
    unsigned char rows = adv.rows;
    if (r0 >= 30 && !b12_p_rect((unsigned char)(r0 - 30), c0, whp)) return 0;
    if ((unsigned char)(r0 + 30) < rows && !b12_p_rect((unsigned char)(r0 + 30), c0, whp)) return 0;
    if (r0 >= 60 && !b12_p_rect((unsigned char)(r0 - 60), c0, whp)) return 0;
    if ((unsigned char)(r0 + 60) < rows && !b12_p_rect((unsigned char)(r0 + 60), c0, whp)) return 0;
    return 1;
}

#define B12_WHP(w, h, p1) ((unsigned char)(((w) << 4) | ((h) << 1) | (p1)))

static void adv_paint_para_tall_b12(unsigned char rows, unsigned char cols) {
    unsigned char pass, r, c, c_lim, sr, even_sr, kind, wide6, wide8, ok_tree, ok_eden, sk, r_al, w_ok;
    for (pass = 0; pass < 2; pass++) {
        for (r = 6; (unsigned char)(r + 1) < rows; r++) {
            sr = (unsigned char)(r + ARENA_ROW_OFF);
            while (sr >= 30) sr = (unsigned char)(sr - 30);
            even_sr = (unsigned char)((sr & 1) == 0);
            c_lim = (!adv.has_portal && adv.boss_col > 8 && r < 18) ? adv.boss_col : cols;
            b12_rp = arena_map + ADV_ROW_OFF(r, rows, cols);
            c = (unsigned char)((4 + ((r & 3) << 1)) & 0xFE);
            while ((unsigned char)(c + 6) < c_lim) {
                if (B12_IS_ICE_GND(b12_rp[c]) && B12_IS_ICE_GND(b12_rp[c + 1]) &&
                    B12_IS_ICE_GND(b12_rp[c + 2]) && B12_IS_ICE_GND(b12_rp[c + 3]) &&
                    b12_p_rect((unsigned char)(r - 2), c, B12_WHP(4, 2, 0))) {
                    wide6 = (unsigned char)((unsigned char)(c + 8) < c_lim &&
                            B12_IS_ICE_GND(b12_rp[c + 4]) && B12_IS_ICE_GND(b12_rp[c + 5]) &&
                            b12_p_rect((unsigned char)(r - 2), (unsigned char)(c + 4), B12_WHP(2, 2, 0)));
                    wide8 = (unsigned char)(wide6 && (unsigned char)(c + 10) < c_lim &&
                            B12_IS_ICE_GND(b12_rp[c + 6]) && B12_IS_ICE_GND(b12_rp[c + 7]) &&
                            b12_p_rect((unsigned char)(r - 2), (unsigned char)(c + 6), B12_WHP(2, 2, 0)));
                    kind = (unsigned char)(((c >> 2) + r) & 3);
                    if (pass == 0) {
                        if (kind == 1) {
                            b12_pc = c; b12_pp = 4; b12_pp3 = 4;
                            if (wide8 && b12_p_rect((unsigned char)(r - 3), c, B12_WHP(8, 3, 0))) {
                                b12_pr = (unsigned char)(r - 3);
                                b12_p_stamp(b12_tbl_pal8);
                                if (r >= 7 && b12_p_rect((unsigned char)(r - 5), (unsigned char)(c + 4), B12_WHP(3, 2, 0))) {
                                    b12_pr = (unsigned char)(r - 5); b12_pc = (unsigned char)(c + 4);
                                    b12_p_stamp(b12_tbl_rays);
                                }
                                c = (unsigned char)(c + 12);
                            } else if (wide6 && b12_p_rect((unsigned char)(r - 3), c, B12_WHP(6, 3, 0))) {
                                b12_pr = (unsigned char)(r - 3);
                                b12_p_stamp(b12_tbl_pal6);
                                if (r >= 7 && b12_p_rect((unsigned char)(r - 5), (unsigned char)(c + 3), B12_WHP(3, 2, 0))) {
                                    b12_pr = (unsigned char)(r - 5); b12_pc = (unsigned char)(c + 3);
                                    b12_p_stamp(b12_tbl_rays);
                                }
                                c = (unsigned char)(c + 10);
                            } else {
                                b12_pr = (unsigned char)(r - 2);
                                b12_p_stamp(b12_tbl_pal4);
                                c = (unsigned char)(c + 8);
                            }
                            continue;
                        } else if (kind == 3) {
                            b12_pr = (unsigned char)(r - 2); b12_pc = c; b12_pp = 4; b12_pp3 = 4;
                            if (wide6) {
                                b12_p_stamp(b12_tbl_mtn6);
                                c = (unsigned char)(c + 10);
                            } else {
                                b12_p_stamp(b12_tbl_mtn4);
                                c = (unsigned char)(c + 8);
                            }
                            continue;
                        }
                    } else {
                        ok_tree = even_sr
                            ? (unsigned char)(b12_p_rect((unsigned char)(r - 4), c, B12_WHP(4, 4, 0)) &&
                                              b12_p_wrap((unsigned char)(r - 4), c, B12_WHP(4, 4, 0)))
                            : (unsigned char)(r >= 7 && b12_p_rect((unsigned char)(r - 5), c, B12_WHP(4, 5, 0)) &&
                                              b12_p_wrap((unsigned char)(r - 5), c, B12_WHP(4, 4, 0)));
                        ok_eden = (unsigned char)(even_sr && b12_p_wrap((unsigned char)(r - 2), c, B12_WHP(4, 2, 0)));
                        if (kind == 0 && ok_tree) {
                            b12_pr = (unsigned char)(r - 4); b12_pc = c;
                            b12_pp = 8; b12_pp3 = even_sr ? 8 : 0xFF;
                            b12_p_stamp(b12_tree_cells);
                            c = (unsigned char)(c + 8);
                            continue;
                        } else if (kind == 2 && ok_eden) {
                            b12_pr = (unsigned char)(r - 2); b12_pc = c; b12_pp = 12; b12_pp3 = 12;
                            b12_p_stamp(b12_tbl_eden4);
                            if (wide6 && b12_p_wrap((unsigned char)(r - 2), (unsigned char)(c + 4), B12_WHP(2, 2, 0))) {
                                b12_pc = (unsigned char)(c + 4); b12_p_stamp(b12_tbl_eden2);
                                c = (unsigned char)(c + 10);
                            } else {
                                c = (unsigned char)(c + 8);
                            }
                            continue;
                        } else if ((kind == 0 || kind == 2) && ok_tree) {
                            b12_pr = (unsigned char)(r - 4); b12_pc = c;
                            b12_pp = 8; b12_pp3 = even_sr ? 8 : 0xFF;
                            b12_p_stamp(b12_tree_cells);
                            c = (unsigned char)(c + 8);
                            continue;
                        } else if ((kind == 0 || kind == 2) && b12_p_wrap((unsigned char)(r - 2), c, B12_WHP(4, 2, 1))) {
                            b12_pr = (unsigned char)(r - 2); b12_pc = c; b12_pp = 4; b12_pp3 = 4;
                            b12_p_stamp((kind == 0) ? b12_tbl_pal4 : b12_tbl_mtn4);
                            c = (unsigned char)(c + 8);
                            continue;
                        }
                    }
                }
                c = (unsigned char)(c + 2);
            }
        }
    }

    /* Pass T2: Big Billowing Cumulus Cloud Banks (6x2 & 4x2), Grand 6x2 Rainbows & Floating Pagoda Islands */
    for (r = 4; (unsigned char)(r + 4) < rows; r = (unsigned char)(r + 6)) {
        sr = (unsigned char)(r + ARENA_ROW_OFF);
        r_al = r;
        while (sr >= 30) sr = (unsigned char)(sr - 30);
        if (sr & 1) r_al++;
        c_lim = (!adv.has_portal && adv.boss_col > 8 && r_al < 18) ? adv.boss_col : cols;
        c = (unsigned char)((4 + ((r_al & 4) ? 6 : 0)) & 0xFE);
        while ((unsigned char)(c + 6) < c_lim) {
            if (b12_p_rect(r_al, c, B12_WHP(4, 2, 0))) {
                sk = (unsigned char)(((c >> 2) + (r_al >> 1)) & 3);
                wide6 = (unsigned char)((unsigned char)(c + 8) < c_lim && b12_p_rect(r_al, c, B12_WHP(6, 2, 0)));
                w_ok = b12_p_wrap(r_al, c, wide6 ? B12_WHP(6, 2, 0) : B12_WHP(4, 2, 0));
                b12_pr = r_al; b12_pc = c;
                if (sk == 2 && b12_p_wrap(r_al, c, B12_WHP(4, 2, 0))) {
                    b12_pp = 8; b12_pp3 = 8; b12_p_stamp(b12_tbl_isle);
                } else if (sk == 1 && wide6) {
                    if (w_ok || b12_p_wrap(r_al, c, B12_WHP(6, 2, 1))) {
                        b12_pp = 4; b12_pp3 = 4; b12_p_stamp(b12_tbl_rbow6);
                    }
                } else if (wide6 && (w_ok || b12_p_wrap(r_al, c, B12_WHP(6, 2, 1)))) {
                    b12_pp = w_ok ? 0 : 4; b12_pp3 = b12_pp;
                    b12_p_stamp(b12_tbl_cld6);
                } else if (b12_p_wrap(r_al, c, B12_WHP(4, 2, 0))) {
                    b12_pp = 0; b12_pp3 = 0; b12_p_stamp(b12_tbl_cld2);
                } else if (b12_p_wrap(r_al, c, B12_WHP(4, 2, 1))) {
                    b12_pp = 4; b12_pp3 = 4; b12_p_stamp(b12_tbl_cld2);
                }
            }
            c = (unsigned char)(c + 12);
        }
    }
}

static void b12_stamp_torii_chk(unsigned int cx_px, unsigned int cy_px, unsigned char rows, unsigned char cols) {
    unsigned char cc, fr, r0, c0;
    const unsigned char *tbl = b12_torii_cells;
    if (!cx_px || cy_px < 34) return;
    cc = (unsigned char)(cx_px >> 3);
    fr = (unsigned char)((cy_px - 10) >> 3); /* floor_row = (cy + 14 - 24) >> 3 */
    if (cc < 1 || cc + 1 >= cols || fr < 3 || fr >= rows) return;
    c0 = (unsigned char)(cc - 1);
    r0 = (unsigned char)(fr - 3);
    b12_fl = (adv_custom_chr & 16) ? 2 : 3;
    while (*tbl != 255) {
        b12_px = (unsigned char)(c0 + tbl[0]);
        b12_py = (unsigned char)(r0 + tbl[1]);
        /* Only stamp over empty air so terrain/spikes/springs are never overwritten */
        if (arena_map[ADV_ROW_OFF(b12_py, rows, cols) + b12_px] == TILE_EMPTY) {
            adv_cst_put_b12(tbl[2]);
        }
        tbl += 3;
    }
    /* Ensure center flame cell (cc, fr-1) gets Pal 3 attribute for bright lantern glow */
    b12_px = cc;
    b12_py = (unsigned char)(fr - 1);
    if (arena_map[ADV_ROW_OFF(b12_py, rows, cols) + b12_px] == TILE_EMPTY) {
        adv_cst_put_b12(TILE_EMPTY);
    }
}

/* Bank 51/52/58/59 flat-stage horizon panoramas are painted in BANK13 (adv_b13_dispatch(4)) from adv_decode.c */

void adv_apply_custom_stamps_b12(void) {
    unsigned char slot;
    brk_active = 0;
    for (b12_i = 0; b12_i < MAX_BRK_DEBRIS; b12_i++) brk_vy[b12_i] = 127;
    if (adv.stage >= ADV_STAGE_COUNT) return;
    adv_b13_mask = 0;
    slot = (unsigned char)((adv.stage << 1) | (adv.zone ? 1 : 0));
    if (adv_custom_chr && (adv_skin_ov[slot] & 1)) {
        adv_skin_ice_b12(adv_skin_ov[slot]);
    }
    b12_off = adv_cst_off[slot];
    if (b12_off) {
        b12_tall = (adv.rows > 26);
        b12_sh = b12_tall ? ((adv.cols > 64) ? 7 : 6) : 8;
        for (;;) {
            b12_op = adv_cst_stream[b12_off++];
            if (!b12_op) break;
            b12_px = adv_cst_stream[b12_off++];
            b12_py = adv_cst_stream[b12_off++];
            b12_fl = adv_cst_stream[b12_off++];
            if (b12_op & 0x80) {
                b12_cnt = (unsigned int)(b12_op & 0x7F);
                b12_t0 = adv_cst_stream[b12_off++];
                b12_t1 = adv_cst_stream[b12_off++];
                while (b12_cnt--) {
                    adv_cst_put_b12(b12_t0);
                    b12_px++;
                    adv_cst_put_b12(b12_t1);
                    b12_px++;
                }
            } else {
                b12_cnt = (unsigned int)b12_op;
                while (b12_cnt--) {
                    adv_cst_put_b12(adv_cst_stream[b12_off++]);
                    b12_px++;
                }
            }
        }
    }
}

/* ==========================================================================
   Title Screen Nametable Renderer + Animated 3-Variant Lightning Engine
   Lives in BANK12 (plenty of ROM headroom) and reuses b12_* BSS scratch so
   WRAM/BSS layout stays identical.
   ========================================================================== */
#include "title_screen_data.h"

#define TL_TMR  b12_c
#define TL_WAIT b12_rw
#define TL_BOLT b12_lim
#define TL_X    b12_dx
#define TL_FLIP b12_fl
#define TL_LAST b12_sr

/* Curated storm sky strike columns flanking BOWKAI TURBO, moon, and castle */
static const unsigned char title_bolt_xs[6] = { 8, 192, 24, 204, 16, 180 };

static void b12_put_str(unsigned char x, unsigned char y, const char *s) {
    vram_adr(NTADR_A(x, y));
    while (*s) {
        vram_put((unsigned char)*s++);
    }
}

void draw_title_screen_b12(void) {
    MMC1_SET_CHR0(TITLE_CHR0_BANK);
    mmc1_set_chr1(19);
    pal_bg(title_bg_pal);
    pal_col(30, 0x28); /* Bright electric yellow-gold for P4 & lightning bolts */

    vram_adr(NAMETABLE_A);
    vram_write(title_art_map, 448); /* Rows 0..13: full pixel-art BOWKAI TURBO scene */
    vram_fill(TILE_EMPTY, 512);     /* Rows 14..29: night sky foreground */

    b12_put_str(9, 14, "ADVENTURE MODE");
    b12_put_str(9, 16, "MULTIPLAYER");
    b12_put_str(9, 18, "SHOOTING RANGE");
    vram_adr(NTADR_A(7, (unsigned char)(14 + (title_sel << 1))));
    vram_put(TILE_CURSOR);

    /* Moonlit night ground ledge for the 4 fighting archers (row 25, y=200) */
    vram_adr(NTADR_A(0, 25));
    vram_fill(TITLE_GROUND_TILE, 32);

    b12_put_str(5, 27, "GALLIA BELGICA SYSTEMS");

    vram_adr(0x23C0);
    vram_write(title_art_attr, 32);
    vram_fill(0xFF, 32); /* Rows 16..29: Pal 3 (white text, gold cursor, moonlit ledge) */

    TL_TMR = 0;
    TL_WAIT = 24;
    TL_BOLT = 0;
    TL_LAST = 0;
}

void step_title_lightning_b12(void) {
    unsigned char fi, sky, cnt, tile, attr, xy, tc, tr, sx;
    unsigned int off;

    if (!TL_TMR) {
        if (TL_WAIT) {
            TL_WAIT--;
        } else {
            b12_i = rand8();
            TL_BOLT = (unsigned char)(TL_BOLT + 1 + (b12_i & 1));
            if (TL_BOLT >= 3) TL_BOLT = (unsigned char)(TL_BOLT - 3);
            b12_op = (unsigned char)((TL_LAST + 1 + ((b12_i >> 2) & 3)) % 6);
            TL_LAST = b12_op;
            TL_X = title_bolt_xs[b12_op];
            TL_FLIP = (b12_op & 1) ? OAM_FLIP_H : 0;
            TL_TMR = 18;
        }
        oam_hide_rest(spr_idx);
        return;
    }

    if (TL_TMR >= 15) {
        fi = 0;
        sky = 0x0C;
    } else if (TL_TMR >= 11) {
        fi = 1;
        sky = (TL_TMR <= 12) ? 0x11 : 0x0C;
    } else if (TL_TMR >= 5) {
        fi = 2;
        sky = (TL_TMR >= 8 || TL_TMR == 6) ? 0x2C : 0x11;
    } else {
        fi = 3;
        sky = 0x0C;
    }
    pal_col(9, sky);
    pal_col(13, sky);

    /* Map this bolt's 2KB sprite bank into MMC3 R4+R5 ($1800-$1FFF -> tiles 0x80..0xFF) */
    b12_t0 = (unsigned char)(TITLE_BOLT_R4_BASE + (TL_BOLT << 1));
    *(volatile unsigned char *)0x8000 = 4;
    *(volatile unsigned char *)0x8001 = b12_t0;
    *(volatile unsigned char *)0x8000 = 5;
    *(volatile unsigned char *)0x8001 = (unsigned char)(b12_t0 + 1);

    b12_t1 = (unsigned char)((TL_BOLT << 2) | fi);
    off = title_bolt_off[b12_t1];
    cnt = title_bolt_cnt[b12_t1];
    tile = title_bolt_tile0[b12_t1];
    attr = (unsigned char)(OAM_BEHIND | 3 | TL_FLIP);

    while (cnt--) {
        if (spr_idx >= 248) break;
        xy = title_bolt_xy[off++];
        tc = (unsigned char)(xy & 0x0F);
        tr = (unsigned char)(xy >> 4);
        sx = (unsigned char)(TL_X + ((TL_FLIP ? (unsigned char)(5 - tc) : tc) << 3));
        OAM_BUF[spr_idx + 0] = (unsigned char)(tr << 3);
        OAM_BUF[spr_idx + 1] = tile++;
        OAM_BUF[spr_idx + 2] = attr;
        OAM_BUF[spr_idx + 3] = sx;
        spr_idx = (unsigned char)(spr_idx + 4);
    }
    oam_hide_rest(spr_idx);

    TL_TMR--;
    if (!TL_TMR) {
        pal_col(9, 0x0C);
        pal_col(13, 0x0C);
        b12_i = rand8();
        TL_WAIT = ((b12_i & 7) == 0) ? 16 : (unsigned char)(52 + (b12_i & 63));
    }
}
