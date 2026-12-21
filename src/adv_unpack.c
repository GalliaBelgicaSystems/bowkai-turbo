/* BANK4: Adventure RLE unpacker — executes from the same switchable bank
   that holds the stage RLE (src/adv_rle.c), so it reads data directly with
   no bank switch inside. Invoked via the tiny fixed-bank trampoline
   adv_decode_rle_fixed() which maps BANK4, calls here, then restores BANK2.
   Tables below are const (RODATA4); function autos live on the shared C
   stack (compiled without -Cl; see Makefile). */
#include "game.h"
#include "gashadokuro_map.h"

#define B4_LO_CNT 7

/* Per-stage biome decoration, indexed by stage (no stage-number tests). */
static const unsigned char u_biome_top[B4_LO_CNT] = {
    TILE_STONE_TOP, TILE_CASTLE_TOP, TILE_CASTLE_TOP, TILE_SAND_TOP,
    TILE_SNOW_TOP, TILE_STONE_TOP, TILE_CASTLE_TOP
};
static const unsigned char u_biome_fill[B4_LO_CNT] = {
    TILE_STONE, TILE_CASTLE_FILL, TILE_CASTLE_FILL, TILE_SAND_FILL,
    TILE_SNOW_FILL, TILE_STONE, TILE_CASTLE_FILL
};
/* Ceiling icicles (snow) and cactus picks (desert) per stage. */
static const unsigned char u_icicle[B4_LO_CNT] = { 0, 0, 0, 0, 1, 0, 0 };
static const unsigned char u_cactus[B4_LO_CNT] = { 0, 0, 0, 1, 0, 0, 0 };

/* Stage RLE (stages 0..6) lives in BANK4 with this unpacker; stages 7..11 live in BANK9. */
extern const unsigned char adv_stage_0_rle[];
extern const unsigned char adv_stage_1_rle[];
extern const unsigned char adv_stage_2_rle[];
extern const unsigned char adv_stage_3_rle[];
extern const unsigned char adv_stage_4_rle[];
extern const unsigned char adv_stage_5_rle[];
extern const unsigned char adv_stage_6_rle[];

static const unsigned char * const u_rle_tbl[B4_LO_CNT] = {
    adv_stage_0_rle, adv_stage_1_rle, adv_stage_2_rle, adv_stage_3_rle,
    adv_stage_4_rle, adv_stage_5_rle, adv_stage_6_rle
};

extern const unsigned char adv_b4_cols[B4_LO_CNT];
extern const unsigned char adv_b4_rows[B4_LO_CNT];
extern const unsigned char adv_b4_boss_col[B4_LO_CNT];
extern const unsigned char adv_b4_boss_flr[B4_LO_CNT];
extern const unsigned int  adv_b4_chk_x[B4_LO_CNT];
extern const unsigned int  adv_b4_chk_y[B4_LO_CNT];
extern const unsigned int  adv_b4_chk2_x[B4_LO_CNT];
extern const unsigned int  adv_b4_chk2_y[B4_LO_CNT];
extern const unsigned int  adv_b4_chk3_x[B4_LO_CNT];
extern const unsigned int  adv_b4_chk3_y[B4_LO_CNT];
extern const unsigned char adv_b4_sp_x[B4_LO_CNT];
extern const unsigned char adv_b4_sp_y[B4_LO_CNT];
extern const AdvEnDef * const adv_b4_en[B4_LO_CNT];
extern const AdvEnDef * const adv_b4_haz[B4_LO_CNT];
extern const AdvPupDef * const adv_b4_pup[B4_LO_CNT];

static unsigned char u_char_to_tile(unsigned char stage, char ch) {
    switch (ch) {
        case '#': return u_biome_top[stage];
        case '%': return u_biome_fill[stage];
        case '=': return TILE_WOOD;
        case '|': return TILE_PILLAR;
        case '*': return TILE_CRACKED;
        case '-': return TILE_BRIDGE;
        case '^': return TILE_SPIKE_UP;
        case 'v': return u_icicle[stage] ? TILE_ICICLE_DN : TILE_SPIKE_DN;
        case '<': return TILE_SPIKE_L;
        case '>': return TILE_SPIKE_R;
        case 'C': return TILE_CRUMBLE;
        case 'I': return TILE_ICE;
        case 'S': return TILE_SPRING;
        case '}': return TILE_RAW_SPR_R;
        case '{': return TILE_RAW_SPR_L;
        case 'G': return TILE_TARGET;
        case 'D': return TILE_GATE;
        case 'd': return TILE_GATE_OPEN;
        case 'X': return TILE_CRUMBLE_SHK;
        case 'O': return TILE_PORTAL;
        case 'L': return TILE_LANTERN;
        case 'B': return u_cactus[stage] ? TILE_CACTUS : TILE_BAMBOO;
        case 'F': return u_cactus[stage] ? TILE_CACTUS : TILE_BAMBOO_LF;
        case 'W': return TILE_SHOJI;
        case 'T': return TILE_TORII_L;
        case 'M': return TILE_TORII_M;
        case 'R': return TILE_TORII_R;
        case 'P': return TILE_TORII_P;
        case '/': return TILE_ROOF_L;
        case '\\':return TILE_ROOF_R;
        case 'A': return TILE_MOUNT;
        default:  return TILE_EMPTY;
    }
}

static const unsigned char u_q_mask[4] = { 0x03, 0x0C, 0x30, 0xC0 };
static const unsigned char u_q_val[16] = {
    0x00, 0x00, 0x00, 0x00,
    0x01, 0x04, 0x10, 0x40,
    0x02, 0x08, 0x20, 0x80,
    0x03, 0x0C, 0x30, 0xC0
};

static unsigned char u_tile_pal(unsigned char t) {
    if (t == TILE_STONE_TOP || t == TILE_STONE || (t >= TILE_CRACKED && t <= TILE_SAND_FILL) ||
        t == TILE_BAMBOO || t == TILE_BAMBOO_LF || t == TILE_MOUNT || t == TILE_CRUMBLE)
        return 1;
    if ((t >= TILE_SPIKE_UP && t <= TILE_PORTAL) || t == TILE_ICICLE_DN ||
        t == TILE_SPIKE_L || t == TILE_SPIKE_R || t == TILE_ICE || t == TILE_GATE)
        return 2;
    if (t == TILE_STAR_FULL || t == TILE_AMMO_FULL || t == TILE_HEART_FULL ||
        t == TILE_SPRING || t == TILE_RAW_SPR_R || t == TILE_RAW_SPR_L || t == TILE_TARGET)
        return 3;
    return 0;
}

void adv_decode_bank4(unsigned char stage) {
    const unsigned char *rle;
    const AdvEnDef *ets;
    const AdvPupDef *pus;
    unsigned char ncols, nrows, r, c, t, cnt, p2, sr, sh;
    unsigned char q, rem, n, row_qhi;
    unsigned int aidx;
    unsigned char tall;
    unsigned char *ap;
    const unsigned char *pv;
    if (stage >= B4_LO_CNT) stage = 0;
    ncols = adv_b4_cols[stage];
    nrows = adv_b4_rows[stage];
    adv.cols = ncols;
    adv.rows = nrows;
    adv.boss_col = adv_b4_boss_col[stage];
    adv.boss_floor_y = adv_b4_boss_flr[stage]
                       ? ((unsigned int)ARENA_Y_TOP + ((unsigned int)adv_b4_boss_flr[stage] << 3))
                       : 0;
    adv.has_portal = 0;
    adv.chk_x = adv_b4_chk_x[stage];
    adv.chk_y = adv_b4_chk_y[stage];
    adv.chk2_x = adv_b4_chk2_x[stage];
    adv.chk2_y = adv_b4_chk2_y[stage];
    adv_chk3_x = adv_b4_chk3_x[stage];
    adv_chk3_y = adv_b4_chk3_y[stage];
    if (adv_b4_sp_x[stage]) {
        adv.px = (unsigned int)adv_b4_sp_x[stage] << 3;
        adv.py = (unsigned int)ARENA_Y_TOP + ((unsigned int)(adv_b4_sp_y[stage] + 2) << 3) - PLR_H;
    }

    ets = adv_b4_en[stage];
    for (c = 0; c < MAX_ADV_ENEMIES; c++) {
        const AdvEnDef *e = &ets[c];
        adv.en_type[c] = e->type;
        adv.en_x[c]    = e->x;
        adv.en_y[c]    = e->y;
        adv.en_vx[c]   = e->vx;
        adv.en_vy[c]   = (e->type == EN_NINJA) ? 0 : ((e->type == EN_BAT && e->vx == 0 && e->tmr) ? -1 : 1);
        adv.en_hp[c]   = (e->type == EN_ONI) ? 3 : 1;
        adv.en_minx[c] = e->minx;
        adv.en_maxx[c] = e->maxx;
        adv.en_tmr[c]  = e->tmr;
    }
    ets = adv_b4_haz[stage];
    for (c = 0; c < MAX_ADV_HAZARDS; c++) {
        const AdvEnDef *hz = &ets[c];
        adv.ah_active[c] = hz->type;
        adv.ah_x[c]      = (hz->type == HZ_FIREBAR) ? 0 : hz->x;
        adv.ah_y[c]      = hz->y;
        adv.ah_vx[c]     = hz->vx;
        adv.ah_minx[c]   = hz->minx;
        adv.ah_maxx[c]   = hz->maxx;
        ah_mode[c]       = hz->tmr;
        ah_wait[c]       = 0;
    }
    for (c = 0; c < MAX_ADV_HAZARDS_EX; c++) {
        const AdvEnDef *hz = &ets[MAX_ADV_HAZARDS + c];
        ah2_active[c] = hz->type;
        ah2_x[c]      = (hz->type == HZ_FIREBAR) ? 0 : hz->x;
        ah2_y[c]      = hz->y;
        ah2_vx[c]     = hz->vx;
        ah2_minx[c]   = hz->minx;
        ah2_maxx[c]   = hz->maxx;
        ah_mode[MAX_ADV_HAZARDS + c] = hz->tmr;
        ah_wait[MAX_ADV_HAZARDS + c] = 0;
    }
    pus = adv_b4_pup[stage];
    for (c = 0; c < MAX_ADV_PUPS; c++) {
        const AdvPupDef *pu = &pus[c];
        adv.ap_type[c] = pu->type;
        adv.ap_x[c]    = pu->x;
        adv.ap_y[c]    = pu->y;
    }

    rle = u_rle_tbl[stage];
    tall = (nrows > 26);
    r = 0; c = 0;
    {
        unsigned int row_off = 0;
        unsigned int row_step = tall ? ((ncols > 96) ? 128U : ((ncols > 64) ? 96U : 64U)) : 256U;
        unsigned char *dst = arena_map;
        unsigned char *row_ap = adv_attrs;
        row_qhi = (unsigned char)(ARENA_ROW_OFF & 2);
        while (*rle) {
            audio_pump_fixed();
            cnt = *rle++;
            t = u_char_to_tile(stage, (char)(*rle++));
            p2 = (t != TILE_EMPTY) ? u_tile_pal(t) : 0;
            if (p2 == 0) {
                while (cnt && r < nrows) {
                    rem = (unsigned char)(ncols - c);
                    n = (cnt < rem) ? cnt : rem;
                    cnt = (unsigned char)(cnt - n);
                    c = (unsigned char)(c + n);
                    memfill(dst, t, n);
                    dst += n;
                    if (c == ncols) {
                        c = 0; r++;
                        row_off += row_step;
                        dst = arena_map + row_off;
                        if (!tall) {
                            sr = (unsigned char)(r + ARENA_ROW_OFF);
                            row_qhi = (unsigned char)(sr & 2);
                            row_ap = adv_attrs + (((unsigned int)(sr >> 2)) << 6);
                        }
                        audio_pump_fixed();
                    }
                }
            } else if (!tall) {
                pv = &u_q_val[p2 << 2];
                while (cnt-- && r < nrows) {
                    q = (unsigned char)(row_qhi | ((c & 2) >> 1));
                    ap = row_ap + (c >> 2);
                    *dst++ = t;
                    *ap = (unsigned char)((*ap & ~(unsigned int)u_q_mask[q]) | pv[q]);
                    c++;
                    if (c == ncols) {
                        c = 0; r++;
                        row_off += row_step;
                        dst = arena_map + row_off;
                        sr = (unsigned char)(r + ARENA_ROW_OFF);
                        row_qhi = (unsigned char)(sr & 2);
                        row_ap = adv_attrs + (((unsigned int)(sr >> 2)) << 6);
                        audio_pump_fixed();
                    }
                }
            } else {
                pv = &u_q_val[p2 << 2];
                while (cnt-- && r < nrows) {
                    if (!(c & 15)) audio_pump_fixed();
                    *dst++ = t;
                    sr = (unsigned char)((r + ARENA_ROW_OFF) % 30);
                    q = (unsigned char)((sr & 2) | ((c & 2) >> 1));
                    if (ncols > 64) {
                        aidx = (((unsigned int)(sr >> 2) & 7) << 6) | (c >> 2);
                    } else {
                        aidx = (((unsigned int)(sr >> 2) & 7) << 3) | ((c & 31) >> 2) |
                               ((c & 32) ? 64 : 0);
                    }
                    ap = adv_attrs + aidx;
                    *ap = (unsigned char)((*ap & ~(unsigned int)u_q_mask[q]) | pv[q]);
                    c++;
                    if (c == ncols) {
                        c = 0; r++;
                        row_off += row_step;
                        dst = arena_map + row_off;
                        audio_pump_fixed();
                    }
                }
            }
        }
    }
    /* Stage 6 (Tiger Lair): clear boss chamber & stamp giant Gashadokuro BG boss */
    if (stage == 6) {
        unsigned char oc, orow;
        for (orow = 1; orow < 22; orow++) {
            unsigned int ro = (unsigned int)orow << 8;
            audio_pump_fixed();
            for (oc = (unsigned char)(adv.boss_col + 1); oc < (unsigned char)(adv.boss_col + 31); oc++) {
                arena_map[ro + oc] = TILE_EMPTY;
            }
        }
        for (orow = 0; orow < GASHA_TH; orow++) {
            unsigned int ro = (unsigned int)(orow + 1) << 8;
            sr = (unsigned char)(orow + 4);
            audio_pump_fixed();
            for (oc = 0; oc < GASHA_TW; oc++) {
                c = (unsigned char)(adv.boss_col + 18 + oc);
                arena_map[ro + c] = gasha_tile_map[orow][oc];
                sh = (unsigned char)(((sr & 2) << 1) | (c & 2));
                aidx = (((unsigned int)sr >> 2) << 6) | (c >> 2);
                adv_attrs[aidx] |= (unsigned char)(3 << sh);
            }
        }
    }
}

/* Tall Heaven / Paradise Multi-Deck Scenery (Stages 10-12, placed in BANK4 with 6.6KB free!). */
#define B4_IS_GND(x) (((x) >= 0x60 && (x) <= 0x67) || (x) == TILE_ICE)
static const unsigned char b4_qinv[4] = { 0xFC, 0xF3, 0xCF, 0x3F };
static const unsigned char b4_tbl_pal8[] = {
    2,0,0xD1, 3,0,0xD2, 4,0,0xD3,
    0,1,0xD4, 1,1,0xD5, 2,1,0xD6, 3,1,0xD7, 4,1,0xD8, 5,1,0xD9, 6,1,0xDA, 7,1,0xDB,
    0,2,0xEC, 1,2,0xFF, 2,2,0xFF, 3,2,0xDC, 4,2,0xFF, 5,2,0xFF, 6,2,0xEC, 7,2,0xEE, 255
};
static const unsigned char b4_tbl_pal6[] = {
    1,0,0xD1, 2,0,0xD2, 3,0,0xD3,
    0,1,0xD5, 1,1,0xD6, 2,1,0xD7, 3,1,0xD8, 4,1,0xD9, 5,1,0xDB,
    0,2,0xEC, 1,2,0xFF, 2,2,0xDC, 3,2,0xFF, 4,2,0xEC, 5,2,0xEE, 255
};
static const unsigned char b4_tbl_pal4[] = {
    1,0,0xFE,
    0,1,0xEC, 1,1,0xFF, 2,1,0xEE, 3,1,0xEC, 255
};
static const unsigned char b4_tbl_rays[] = {
    0,1,0xE9, 1,1,0xEA, 1,0,0xE9, 2,0,0xEA, 255
};
static const unsigned char b4_tbl_eden4[] = {
    0,0,0xF2, 1,0,0xF3, 2,0,0xF2, 3,0,0xF3,
    0,1,0xF4, 1,1,0xF5, 2,1,0xF4, 3,1,0xF5, 255
};
static const unsigned char b4_tbl_eden2[] = {
    0,0,0xF2, 1,0,0xF3, 0,1,0xF4, 1,1,0xF5, 255
};
static const unsigned char b4_tbl_mtn6[] = {
    1,0,0xFA, 2,0,0xFB, 4,0,0xFA,
    0,1,0xFC, 1,1,0xDD, 2,1,0xDD, 3,1,0xFC, 4,1,0xDD, 5,1,0xFD, 255
};
static const unsigned char b4_tbl_mtn4[] = {
    1,0,0xFA, 2,0,0xFB,
    0,1,0xFC, 1,1,0xDD, 2,1,0xDD, 3,1,0xFD, 255
};
static const unsigned char b4_tbl_cld6[] = {
    0,0,0xE3, 1,0,0xE4, 2,0,0xE4, 3,0,0xE4, 4,0,0xE4, 5,0,0xE5,
    0,1,0xE6, 1,1,0xE7, 2,1,0xE7, 3,1,0xE7, 4,1,0xE7, 5,1,0xE8, 255
};
static const unsigned char b4_tbl_cld2[] = {
    0,0,0xE3, 1,0,0xE4, 2,0,0xE4, 3,0,0xE5,
    0,1,0xE6, 1,1,0xE7, 2,1,0xE7, 3,1,0xE8, 255
};
static const unsigned char b4_tbl_rbow6[] = {
    0,0,0xC9, 1,0,0xCA, 2,0,0xCB, 3,0,0xCC, 4,0,0xCD, 5,0,0xCE,
    0,1,0xCF, 5,1,0xD0, 255
};
static const unsigned char b4_tbl_isle[] = {
    0,0,0xEB, 1,0,0xEB, 2,0,0xED, 3,0,0xEB, 255
};
static const unsigned char b4_tree_cells[] = {
    0,0,149, 1,0,150, 2,0,151, 3,0,152,
    0,1,153, 1,1,154, 2,1,155, 3,1,156,
    0,2,157, 1,2,158, 2,2,159, 3,2,160,
    1,3,161, 2,3,162, 255
};

static unsigned char b4_pr, b4_pc, b4_pp, b4_pp3, b4_dx, b4_dy;
static unsigned int  b4_stride, b4_idx;

static void __fastcall__ b4_set_attr_tall_rc(unsigned char r, unsigned char c, unsigned char pal4) {
    unsigned char sr = (unsigned char)(r + ARENA_ROW_OFF);
    unsigned char q;
    while (sr >= 30) sr = (unsigned char)(sr - 30);
    q = (unsigned char)((sr & 2) | ((c & 2) >> 1));
    if (adv.cols > 64) b4_idx = (((unsigned int)(sr >> 2) & 7) << 6) | (c >> 2);
    else b4_idx = (((unsigned int)(sr >> 2) & 7) << 3) | ((c & 31) >> 2) | ((c & 32) ? 64 : 0);
    adv_attrs[b4_idx] = (unsigned char)((adv_attrs[b4_idx] & b4_qinv[q]) | u_q_val[pal4 | q]);
}

static void __fastcall__ b4_p_stamp(const unsigned char *tbl) {
    unsigned char rr, cc, p;
    while (*tbl != 255) {
        cc = (unsigned char)(b4_pc + tbl[0]);
        rr = (unsigned char)(b4_pr + tbl[1]);
        b4_idx = ADV_ROW_OFF(rr, adv.rows, adv.cols) + cc;
        if (arena_map[b4_idx] == TILE_EMPTY) {
            arena_map[b4_idx] = tbl[2];
            p = (tbl[1] == 3) ? b4_pp3 : b4_pp;
            if (p != 0xFF) b4_set_attr_tall_rc(rr, cc, p);
        }
        tbl += 3;
    }
}

static unsigned char __fastcall__ b4_p_rect(unsigned char r0, unsigned char whp) {
    unsigned char *p;
    unsigned char t, w = (unsigned char)(whp >> 4), h = (unsigned char)((whp >> 1) & 7), p1_ok = (unsigned char)(whp & 1);
    if (r0 < 2 || (unsigned int)r0 + h >= adv.rows || b4_pc < 2 || (unsigned int)b4_pc + w >= adv.cols) return 0;
    p = arena_map + ADV_ROW_OFF(r0, adv.rows, adv.cols) + b4_pc;
    for (b4_dy = 0; b4_dy < h; b4_dy++) {
        for (b4_dx = 0; b4_dx < w; b4_dx++) {
            t = p[b4_dx];
            if (t == TILE_EMPTY) continue;
            if (!p1_ok) return 0;
            if ((t >= 0x95 && t <= 0xA9) || (t >= 0xE3 && t <= 0xE8) ||
                t == 0xEB || t == 0xED || (t >= 0xF2 && t <= 0xF5) ||
                (t >= 0x8F && t <= 0x92) || t == TILE_SPRING) return 0;
        }
        p += b4_stride;
    }
    return 1;
}

static unsigned char __fastcall__ b4_p_wrap(unsigned char r0, unsigned char whp) {
    unsigned char rr = r0, rows = adv.rows;
    while (rr >= 30) {
        rr = (unsigned char)(rr - 30);
        if (!b4_p_rect(rr, whp)) return 0;
    }
    rr = r0;
    while ((unsigned char)(rr + 30) < rows) {
        rr = (unsigned char)(rr + 30);
        if (!b4_p_rect(rr, whp)) return 0;
    }
    return 1;
}

static void __fastcall__ b4_p_put(const unsigned char *tbl, unsigned char r0, unsigned char p) {
    b4_pr = r0; b4_pp = p; b4_pp3 = p;
    b4_p_stamp(tbl);
}

#define B4_WHP(w, h, p1) ((unsigned char)(((w) << 4) | ((h) << 1) | (p1)))

void adv_paint_para_tall_b4(void) {
    unsigned char rows = adv.rows, cols = adv.cols;
    unsigned char pass, r, c, c_lim, sr, even_sr, kind, wide6, wide8, ok_tree, ok_eden, sk, r_al, w_ok;
    unsigned char *rp;
    b4_stride = (cols > 64) ? 128U : 64U;
    for (pass = 0; pass < 2; pass++) {
        for (r = 6; (unsigned char)(r + 1) < rows; r++) {
            audio_pump_fixed();
            sr = (unsigned char)(r + ARENA_ROW_OFF);
            while (sr >= 30) sr = (unsigned char)(sr - 30);
            even_sr = (unsigned char)((sr & 1) == 0);
            c_lim = (!adv.has_portal && adv.boss_col > 8 && r < 18) ? adv.boss_col : cols;
            rp = arena_map + ADV_ROW_OFF(r, rows, cols);
            c = (unsigned char)((4 + ((r & 3) << 1)) & 0xFE);
            while ((unsigned char)(c + 6) < c_lim) {
                audio_pump_fixed();
                b4_pc = c;
                if (B4_IS_GND(rp[c]) && B4_IS_GND(rp[c + 1]) &&
                    B4_IS_GND(rp[c + 2]) && B4_IS_GND(rp[c + 3]) &&
                    b4_p_rect((unsigned char)(r - 2), B4_WHP(4, 2, 0))) {
                    b4_pc = (unsigned char)(c + 4);
                    wide6 = (unsigned char)((unsigned char)(c + 8) < c_lim &&
                            B4_IS_GND(rp[c + 4]) && B4_IS_GND(rp[c + 5]) &&
                            b4_p_rect((unsigned char)(r - 2), B4_WHP(2, 2, 0)));
                    b4_pc = (unsigned char)(c + 6);
                    wide8 = (unsigned char)(wide6 && (unsigned char)(c + 10) < c_lim &&
                            B4_IS_GND(rp[c + 6]) && B4_IS_GND(rp[c + 7]) &&
                            b4_p_rect((unsigned char)(r - 2), B4_WHP(2, 2, 0)));
                    b4_pc = c;
                    kind = (unsigned char)(((c >> 2) + r) & 3);
                    if (pass == 0) {
                        if (kind == 1) {
                            if (wide8 && b4_p_rect((unsigned char)(r - 3), B4_WHP(8, 3, 0))) {
                                b4_p_put(b4_tbl_pal8, (unsigned char)(r - 3), 4);
                                b4_pc = (unsigned char)(c + 4);
                                if (r >= 7 && b4_p_rect((unsigned char)(r - 5), B4_WHP(3, 2, 0)))
                                    b4_p_put(b4_tbl_rays, (unsigned char)(r - 5), 4);
                                c = (unsigned char)(c + 12);
                            } else if (wide6 && b4_p_rect((unsigned char)(r - 3), B4_WHP(6, 3, 0))) {
                                b4_p_put(b4_tbl_pal6, (unsigned char)(r - 3), 4);
                                b4_pc = (unsigned char)(c + 3);
                                if (r >= 7 && b4_p_rect((unsigned char)(r - 5), B4_WHP(3, 2, 0)))
                                    b4_p_put(b4_tbl_rays, (unsigned char)(r - 5), 4);
                                c = (unsigned char)(c + 10);
                            } else {
                                b4_p_put(b4_tbl_pal4, (unsigned char)(r - 2), 4);
                                c = (unsigned char)(c + 8);
                            }
                            continue;
                        } else if (kind == 3) {
                            b4_p_put(wide6 ? b4_tbl_mtn6 : b4_tbl_mtn4, (unsigned char)(r - 2), 4);
                            c = (unsigned char)(c + (wide6 ? 10 : 8));
                            continue;
                        }
                    } else {
                        ok_tree = even_sr
                            ? (unsigned char)(b4_p_rect((unsigned char)(r - 4), B4_WHP(4, 4, 0)) &&
                                              b4_p_wrap((unsigned char)(r - 4), B4_WHP(4, 4, 0)))
                            : (unsigned char)(r >= 7 && b4_p_rect((unsigned char)(r - 5), B4_WHP(4, 5, 0)) &&
                                              b4_p_wrap((unsigned char)(r - 5), B4_WHP(4, 4, 0)));
                        ok_eden = (unsigned char)(even_sr && b4_p_wrap((unsigned char)(r - 2), B4_WHP(4, 2, 0)));
                        if (kind == 2 && ok_eden) {
                            b4_p_put(b4_tbl_eden4, (unsigned char)(r - 2), 12);
                            b4_pc = (unsigned char)(c + 4);
                            if (wide6 && b4_p_wrap((unsigned char)(r - 2), B4_WHP(2, 2, 0))) {
                                b4_p_put(b4_tbl_eden2, (unsigned char)(r - 2), 12);
                                c = (unsigned char)(c + 10);
                            } else {
                                c = (unsigned char)(c + 8);
                            }
                            continue;
                        } else if ((kind == 0 || kind == 2) && ok_tree) {
                            b4_pr = (unsigned char)(r - 4);
                            b4_pp = 8; b4_pp3 = even_sr ? 8 : 0xFF;
                            b4_p_stamp(b4_tree_cells);
                            c = (unsigned char)(c + 8);
                            continue;
                        } else if ((kind == 0 || kind == 2) && b4_p_wrap((unsigned char)(r - 2), B4_WHP(4, 2, 1))) {
                            b4_p_put((kind == 0) ? b4_tbl_pal4 : b4_tbl_mtn4, (unsigned char)(r - 2), 4);
                            c = (unsigned char)(c + 8);
                            continue;
                        }
                    }
                }
                c = (unsigned char)(c + 2);
            }
        }
    }

    for (r = 4; (unsigned char)(r + 4) < rows; r = (unsigned char)(r + 6)) {
        audio_pump_fixed();
        sr = (unsigned char)(r + ARENA_ROW_OFF);
        r_al = r;
        while (sr >= 30) sr = (unsigned char)(sr - 30);
        if (sr & 1) r_al++;
        c_lim = (!adv.has_portal && adv.boss_col > 8 && r_al < 18) ? adv.boss_col : cols;
        c = (unsigned char)((4 + ((r_al & 4) ? 6 : 0)) & 0xFE);
        while ((unsigned char)(c + 6) < c_lim) {
            audio_pump_fixed();
            b4_pc = c;
            if (b4_p_rect(r_al, B4_WHP(4, 2, 0))) {
                sk = (unsigned char)(((c >> 2) + (r_al >> 1)) & 3);
                wide6 = (unsigned char)((unsigned char)(c + 8) < c_lim && b4_p_rect(r_al, B4_WHP(6, 2, 0)));
                w_ok = b4_p_wrap(r_al, wide6 ? B4_WHP(6, 2, 0) : B4_WHP(4, 2, 0));
                if (sk == 2 && b4_p_wrap(r_al, B4_WHP(4, 2, 0))) {
                    b4_p_put(b4_tbl_isle, r_al, 8);
                } else if (sk == 1 && wide6) {
                    if (w_ok || b4_p_wrap(r_al, B4_WHP(6, 2, 1))) b4_p_put(b4_tbl_rbow6, r_al, 4);
                } else if (wide6 && (w_ok || b4_p_wrap(r_al, B4_WHP(6, 2, 1)))) {
                    b4_p_put(b4_tbl_cld6, r_al, w_ok ? 0 : 4);
                } else if (b4_p_wrap(r_al, B4_WHP(4, 2, 0))) {
                    b4_p_put(b4_tbl_cld2, r_al, 0);
                } else if (b4_p_wrap(r_al, B4_WHP(4, 2, 1))) {
                    b4_p_put(b4_tbl_cld2, r_al, 4);
                }
            }
            c = (unsigned char)(c + 12);
        }
    }
}
