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
extern const unsigned int  adv_b4_chk_x[B4_LO_CNT];
extern const unsigned int  adv_b4_chk_y[B4_LO_CNT];
extern const unsigned int  adv_b4_chk2_x[B4_LO_CNT];
extern const unsigned int  adv_b4_chk2_y[B4_LO_CNT];
extern const unsigned int  adv_b4_chk3_x[B4_LO_CNT];
extern const unsigned int  adv_b4_chk3_y[B4_LO_CNT];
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
        case 'G': return TILE_TARGET;
        case 'D': return TILE_GATE;
        case 'd': return TILE_GATE_OPEN;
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
        t == TILE_SPRING || t == TILE_TARGET)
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
    adv.has_portal = 0;
    adv.chk_x = adv_b4_chk_x[stage];
    adv.chk_y = adv_b4_chk_y[stage];
    adv.chk2_x = adv_b4_chk2_x[stage];
    adv.chk2_y = adv_b4_chk2_y[stage];
    adv_chk3_x = adv_b4_chk3_x[stage];
    adv_chk3_y = adv_b4_chk3_y[stage];

    ets = adv_b4_en[stage];
    for (c = 0; c < MAX_ADV_ENEMIES; c++) {
        const AdvEnDef *e = &ets[c];
        adv.en_type[c] = e->type;
        adv.en_x[c]    = e->x;
        adv.en_y[c]    = e->y;
        adv.en_vx[c]   = e->vx;
        adv.en_vy[c]   = (e->type == EN_NINJA) ? 0 : ((e->type == EN_BAT && e->vx == 0 && e->tmr) ? -1 : 1);
        adv.en_hp[c]   = 1;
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
    }
    for (c = 0; c < MAX_ADV_HAZARDS_EX; c++) {
        const AdvEnDef *hz = &ets[MAX_ADV_HAZARDS + c];
        ah2_active[c] = hz->type;
        ah2_x[c]      = (hz->type == HZ_FIREBAR) ? 0 : hz->x;
        ah2_y[c]      = hz->y;
        ah2_vx[c]     = hz->vx;
        ah2_minx[c]   = hz->minx;
        ah2_maxx[c]   = hz->maxx;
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
            if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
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
                        if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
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
                        if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
                    }
                }
            } else {
                pv = &u_q_val[p2 << 2];
                while (cnt-- && r < nrows) {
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
                        if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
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
            for (oc = (unsigned char)(adv.boss_col + 1); oc < (unsigned char)(adv.boss_col + 31); oc++) {
                arena_map[ro + oc] = TILE_EMPTY;
            }
        }
        for (orow = 0; orow < GASHA_TH; orow++) {
            unsigned int ro = (unsigned int)(orow + 1) << 8;
            sr = (unsigned char)(orow + 4);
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
