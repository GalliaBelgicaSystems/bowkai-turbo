/* BANK10: Hybrid Runtime Backdrop Painter (Option 1A).
 *
 * Runs right after RLE unpack into arena_map ($6000) and adv_attrs ($7A00)
 * during adv_decode_rle_fixed(). Because all scenery is stamped into empty
 * cells at load time (never baked into RLE), regenerating levels always gets
 * clean, floor-grounded scenery with zero RLE bloat and zero collision impact.
 *
 * Optimized for fast 6502 execution (~5 frames per stage):
 *   - Direct page-byte pointer construction for flat $6000+(r<<8) rows (no ldaxi)
 *   - Split byte tables flat_alo/flat_ahi for adv_attrs (no 16-bit add)
 *   - Pre-shifted palette index bg_pp4 (0/4/8/12) and quadrant bitmask LUTs
 *   - Fast 2x2-aligned block writer for distant mountains, clouds & parallax bands
 *
 * Tile atlas in PT0 stage banks 14..18 (with 3-step parallax banks 19..28):
 *   0x8C..0x8D: Seamless parallax sky cloud band (top/bot)
 *   0x8E..0x8F: Seamless parallax sky wisps / snow / embers / stars
 *   0x90:       Seamless parallax horizon mist / cloud wave
 *   0x91..0xAE: 10x4 Mt. Fuji / Erupting Volcano (30 tiles)
 *   0xAF..0xC0: 4x5  5-Story Pagoda (18 tiles)
 *   0xC1..0xD2: 6x3  Grand Shrine / Temple Hall (18 tiles)
 *   0xD3..0xE0: 4x4  Large Sakura / Frost / Flaming / Celestial Tree (14 tiles)
 *   0xE1..0xEC: 6x2  Distant Mountain Range (12 tiles)
 *   0xED..0xF4: 4x2  Fluffy Cloud / Floating Cloud-Island Shrine (8 tiles)
 *   0xF5..0xFA: 3x2  Distant Village Rooftops (6 tiles)
 *   0xFB..0xFE: 2x2  Pine Bonsai Tree (4 tiles)
 *   0x7B..0x7C: 1x2  Tall Stone Lantern (2 tiles)
 *   0x7D..0x7E: 2x1  Wooden Lattice Fence (2 tiles)
 */
#define ADV_COL_IN_BANK5
#include "game.h"
#include "sfx.h"
#include "adv_common.h"
#include "fuji_map.h"

/* Per-stage Giant 22x10 Mt. Fuji / Volcano theme index (0=normal, 1=icy, 2=hellish, 3=sky) */
static const unsigned char stage_fuji_theme[ADV_STAGE_COUNT] = {
    0, 0, 0, 2, 1, 3, 2, 2, 2, 2, 1, 3
};

/* Prop IDs for per-stage grounded variety recipes */
#define PROP_NONE    0
#define PROP_PAGODA  1
#define PROP_SHRINE  2
#define PROP_TREE    3
#define PROP_VILLAGE 4
#define PROP_BONSAI  5
#define PROP_LANTERN 6
#define PROP_FENCE   7

/* Recipe flags */
#define BG_F_FUJI     0x01  /* Stamp 10x4 Mt. Fuji / Erupting Volcano landmark */
#define BG_F_MTNS     0x02  /* Stamp repeating 6x2 distant mountain range */
#define BG_F_CLOUDS   0x04  /* Stamp 4x2 fluffy clouds / floating sky shrines */
#define BG_F_PCLOUDS  0x08  /* Stamp 3-step parallax cloud ribbons (0x8C..0x8D) */
#define BG_F_PWISPS   0x10  /* Stamp 3-step parallax wisps / snow / embers (0x8E..0x8F) */
#define BG_F_PMIST    0x20  /* Stamp 3-step parallax horizon mist wave (0x90) */

typedef struct {
    unsigned char flags;
    unsigned char prop0;
    unsigned char prop1;
    unsigned char prop2;
    unsigned char prop3;
    unsigned char tree_pal;
    unsigned char vill_pal;
    unsigned char hor_r;    /* Flat-stage horizon base row (bottom of mountains/Fuji) */
} BgRecipe;

static const BgRecipe bg_recipes[ADV_STAGE_COUNT] = {
    /* Stage 1: Sakura Countryside (Normal Japan Lv1: Mt. Fuji, rice paddies/crops, sakura trees, farmhouse, rice haza, fences) */
    { BG_F_FUJI | BG_F_CLOUDS | BG_F_MTNS,
      PROP_TREE, PROP_SHRINE, PROP_VILLAGE, PROP_FENCE, 0, 3, 22 },
    /* Stage 2: Bamboo Hills & Village Outskirts (Normal Japan Lv2: rice terraces/bamboo hills, pine trees, village huts, bamboo fences, signposts) */
    { BG_F_MTNS | BG_F_CLOUDS,
      PROP_TREE, PROP_VILLAGE, PROP_FENCE, PROP_LANTERN, 2, 0, 21 },
    /* Stage 3: Mountain Shrine & Temple Grounds (Normal Japan Lv3: Mt. Fuji, distant shrines, grand temple halls, pagoda, stone lanterns) */
    { BG_F_FUJI | BG_F_MTNS | BG_F_CLOUDS,
      PROP_SHRINE, PROP_PAGODA, PROP_VILLAGE, PROP_LANTERN, 0, 0, 22 },
    /* Stage 4: Demon Spire (Volcanic Hell: erupting volcano, ash clouds, embers, skull pagoda, flaming trees) */
    { BG_F_FUJI | BG_F_CLOUDS | BG_F_PWISPS | BG_F_PCLOUDS,
      PROP_PAGODA, PROP_TREE, PROP_LANTERN, PROP_FENCE, 0, 1, 21 },
    /* Stage 5: Frost Temple (Winter Day: snowy Mt. Fuji, icy mountains, snow, parallax clouds, pagoda, shrine, frosted trees) */
    { BG_F_FUJI | BG_F_MTNS | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS,
      PROP_PAGODA, PROP_TREE, PROP_SHRINE, PROP_BONSAI, 1, 2, 22 },
    /* Stage 6: Sky Shrine (Celestial Sky: golden Mt. Fuji on cloud sea, floating shrines, parallax clouds, pagoda, trees) */
    { BG_F_FUJI | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS | BG_F_PMIST,
      PROP_PAGODA, PROP_TREE, PROP_SHRINE, PROP_LANTERN, 0, 1, 17 },
    /* Stage 7 (Zone 0): Tiger Lair (War-Torn Night: dark mountains, ash, burning village, fences, lanterns) */
    { BG_F_MTNS | BG_F_PWISPS | BG_F_PCLOUDS,
      PROP_VILLAGE, PROP_TREE, PROP_FENCE, PROP_LANTERN, 0, 1, 22 },
    /* Stage 8 (Zone 0): Crimson Keep (Hellish Night: erupting volcano, embers, temple, pagoda, flaming trees) */
    { BG_F_FUJI | BG_F_MTNS | BG_F_PWISPS,
      PROP_SHRINE, PROP_PAGODA, PROP_TREE, PROP_LANTERN, 0, 1, 21 },
    /* Stage 9: Iron Pagoda (Stormy Twilight: mountains, parallax clouds, 5-story pagoda, village, lanterns) */
    { BG_F_MTNS | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS,
      PROP_PAGODA, PROP_VILLAGE, PROP_LANTERN, PROP_FENCE, 0, 1, 22 },
    /* Stage 10: Ember Dunes (Volcanic Inferno: volcano, magma mountains, ash clouds, embers, flaming trees, village) */
    { BG_F_FUJI | BG_F_MTNS | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS,
      PROP_TREE, PROP_VILLAGE, PROP_FENCE, PROP_LANTERN, 0, 1, 22 },
    /* Stage 11: Winter Palace (Arctic Twilight: snowy Mt. Fuji, icy mountains, parallax clouds, snowfall, shrine, frosted trees) */
    { BG_F_FUJI | BG_F_MTNS | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS,
      PROP_SHRINE, PROP_TREE, PROP_PAGODA, PROP_LANTERN, 1, 2, 22 },
    /* Stage 12: Sky Ascent (Celestial Tall Ascent: floating cloud shrines, parallax clouds/stars, Mt. Fuji) */
    { BG_F_FUJI | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS | BG_F_PMIST,
      PROP_PAGODA, PROP_TREE, PROP_LANTERN, PROP_BONSAI, 0, 1, 17 },
};

/* Solid floor tile LUT for 0x10..0x1F (excludes bridge 0x13, spikes 0x14/0x15, portal 0x18) */
static const unsigned char solid_1x[16] = {
    1, 1, 1, 0, 0, 0, 1, 1,
    0, 1, 1, 1, 1, 1, 1, 1
};
#define BG_IS_SOLID(t) (((t) & 0xF0) == 0x10 && solid_1x[(t) & 0x0F])

/* Quadrant attribute bitmasks indexed by q = (sr & 2) | ((c & 2) >> 1) in 0..3 */
static const unsigned char q_mask[4] = { 0x03, 0x0C, 0x30, 0xC0 };
static const unsigned char q_inv[4]  = { 0xFC, 0xF3, 0xCF, 0x3F };
static const unsigned char q_val[16] = {
    0x00, 0x00, 0x00, 0x00,
    0x01, 0x04, 0x10, 0x40,
    0x02, 0x08, 0x20, 0x80,
    0x03, 0x0C, 0x30, 0xC0
};

/* Split low/high byte tables for flat adv_attrs row base ($7A00 + (((r+3)>>2)<<6)) */
static const unsigned char flat_alo[26] = {
    0x00,
    0x40, 0x40, 0x40, 0x40,
    0x80, 0x80, 0x80, 0x80,
    0xC0, 0xC0, 0xC0, 0xC0,
    0x00, 0x00, 0x00, 0x00,
    0x40, 0x40, 0x40, 0x40,
    0x80, 0x80, 0x80, 0x80,
    0xC0
};
static const unsigned char flat_ahi[26] = {
    0x7A,
    0x7A, 0x7A, 0x7A, 0x7A,
    0x7A, 0x7A, 0x7A, 0x7A,
    0x7A, 0x7A, 0x7A, 0x7A,
    0x7B, 0x7B, 0x7B, 0x7B,
    0x7B, 0x7B, 0x7B, 0x7B,
    0x7B, 0x7B, 0x7B, 0x7B,
    0x7B
};
static const unsigned char flat_qhi[26] = {
    2, 0, 0, 2, 2, 0, 0, 2, 2, 0, 0, 2, 2,
    0, 0, 2, 2, 0, 0, 2, 2, 0, 0, 2, 2, 0
};
static const unsigned char flat_r0[26] = {
    0, 1, 1, 3, 3, 5, 5, 7, 7, 9, 9, 11, 11,
    13, 13, 15, 15, 17, 17, 19, 19, 21, 21, 23, 23, 25
};

/* Shared static state in ADV_BSS (~30 bytes total; zero C stack in hot inner calls) */
static unsigned char bg_ncols, bg_nrows, bg_rmax, bg_cmax, bg_tall, bg_wide;
static unsigned char bg_pr, bg_pc, bg_pt, bg_pp4;
static unsigned char bg_q, bg_sr, bg_r0, bg_c0, bg_cur, bg_want;
static unsigned char bg_dr, bg_dc, bg_t;
static unsigned int  bg_aidx, bg_stride;
static unsigned char *bg_p0;
static unsigned char *bg_p1;
static unsigned char *bg_p2;
static unsigned char *bg_ap;

#define SET_FLAT_ROW(ptr, row) do { \
    ((unsigned char *)&(ptr))[0] = 0; \
    ((unsigned char *)&(ptr))[1] = (unsigned char)(0x60 + (row)); \
} while (0)

#define SET_FLAT_AP(row, col) do { \
    ((unsigned char *)&bg_ap)[0] = (unsigned char)(flat_alo[(row)] | ((col) >> 2)); \
    ((unsigned char *)&bg_ap)[1] = flat_ahi[(row)]; \
} while (0)

/* Zero-argument fast attribute-safe tile write using bg_pr, bg_pc, bg_pt, bg_pp4.
   bg_pp4 MUST be pre-shifted palette (0, 4, 8, or 12).
   ONLY writes into TILE_EMPTY and ONLY when the 2x2 attribute block has no
   conflicting non-empty tiles. */
static void bg_put_fast(void) {
    if (!bg_pr || bg_pr >= bg_rmax || !bg_pc || bg_pc >= bg_cmax) return;

    if (!bg_tall) {
        SET_FLAT_ROW(bg_p0, bg_pr);
        if (bg_p0[bg_pc] != TILE_EMPTY) return;

        bg_q = (unsigned char)(flat_qhi[bg_pr] | ((bg_pc & 2) >> 1));
        SET_FLAT_AP(bg_pr, bg_pc);
        bg_want = q_val[bg_pp4 | bg_q];
        if ((*bg_ap & q_mask[bg_q]) != bg_want) {
            bg_r0 = flat_r0[bg_pr];
            bg_c0 = (unsigned char)(bg_pc & 0xFE);
            SET_FLAT_ROW(bg_p1, bg_r0);
            if (bg_p1[bg_c0] | bg_p1[(unsigned char)(bg_c0 + 1)]) return;
            if (bg_r0 < 25) {
                SET_FLAT_ROW(bg_p2, (unsigned char)(bg_r0 + 1));
                if (bg_p2[bg_c0] | bg_p2[(unsigned char)(bg_c0 + 1)]) return;
            }
            *bg_ap = (unsigned char)((*bg_ap & q_inv[bg_q]) | bg_want);
        }
        bg_p0[bg_pc] = bg_pt;
        return;
    }

    /* Tall stage path */
    bg_p0 = bg_wide ? (arena_map + ((unsigned int)bg_pr << 7)) : (arena_map + ((unsigned int)bg_pr << 6));
    if (bg_p0[bg_pc] != TILE_EMPTY) return;

    bg_sr = (unsigned char)(bg_pr + ARENA_ROW_OFF);
    while (bg_sr >= 30) bg_sr = (unsigned char)(bg_sr - 30);
    bg_q = (unsigned char)((bg_sr & 2) | ((bg_pc & 2) >> 1));
    if (bg_wide) {
        bg_aidx = (((unsigned int)(bg_sr >> 2) & 7) << 6) | (bg_pc >> 2);
    } else {
        bg_aidx = (((unsigned int)(bg_sr >> 2) & 7) << 3) | ((bg_pc & 31) >> 2) |
                  ((bg_pc & 32) ? 64 : 0);
    }
    bg_ap = adv_attrs + bg_aidx;
    bg_cur = (unsigned char)(*bg_ap & q_mask[bg_q]);
    bg_want = q_val[bg_pp4 | bg_q];
    if (bg_cur != bg_want) {
        if (bg_cur != 0) return;
        bg_r0 = ((bg_pr + ARENA_ROW_OFF) & 1) ? (unsigned char)(bg_pr - 1) : bg_pr;
        bg_c0 = (unsigned char)(bg_pc & 0xFE);
        bg_p1 = bg_wide ? (arena_map + ((unsigned int)bg_r0 << 7)) : (arena_map + ((unsigned int)bg_r0 << 6));
        if (bg_p1[bg_c0] | bg_p1[(unsigned char)(bg_c0 + 1)]) return;
        if ((unsigned char)(bg_r0 + 1) < bg_nrows) {
            bg_p1 += bg_stride;
            if (bg_p1[bg_c0] | bg_p1[(unsigned char)(bg_c0 + 1)]) return;
        }
        *bg_ap = (unsigned char)((*bg_ap & q_inv[bg_q]) | bg_want);
    }
    bg_p0[bg_pc] = bg_pt;
}

/* Fast 2x2-aligned block writer for flat stages (requires even sr = r+3, even c).
   Checks emptiness + sets attribute quadrant ONCE for all 4 tiles!
   If t_step == 1, writes (t0, t0+1) on top and (t1, t1+1) on bottom;
   if t_step == 0, writes (t0, t0) on top and (t1, t1) on bottom. */
static void bg_put2x2_flat(unsigned char r, unsigned char c,
                           unsigned char t0, unsigned char t1) {
    SET_FLAT_ROW(bg_p0, r);
    SET_FLAT_ROW(bg_p1, (unsigned char)(r + 1));
    bg_c0 = (unsigned char)(c + 1);
    if (bg_p0[c] | bg_p0[bg_c0] | bg_p1[c] | bg_p1[bg_c0]) return;
    bg_q = (unsigned char)(flat_qhi[r] | ((c & 2) >> 1));
    SET_FLAT_AP(r, c);
    *bg_ap = (unsigned char)((*bg_ap & q_inv[bg_q]) | q_val[bg_pp4 | bg_q]);
    bg_p0[c] = t0;
    bg_p0[bg_c0] = (unsigned char)(t0 + bg_t);
    bg_p1[c] = t1;
    bg_p1[bg_c0] = (unsigned char)(t1 + bg_t);
}

#define BG_PUT(r, c, t, p) do { bg_pr = (r); bg_pc = (c); bg_pt = (t); bg_pp4 = (unsigned char)((p) << 2); bg_put_fast(); } while (0)

static unsigned char *bg_row_ptr(unsigned char r) {
    if (!bg_tall) {
        SET_FLAT_ROW(bg_p0, r);
        return bg_p0;
    }
    if (bg_wide) return arena_map + ((unsigned int)r << 7);
    return arena_map + ((unsigned int)r << 6);
}

/* Check if a rectangular region (tw x th) at top-left (r0, c0) is clear */
static unsigned char bg_rect_clear(unsigned char r0, unsigned char c0, unsigned char tw, unsigned char th) {
    if (r0 < 2 || (unsigned int)r0 + th >= bg_nrows || c0 < 2 || (unsigned int)c0 + tw + 1 >= bg_ncols) return 0;
    bg_p0 = bg_row_ptr(r0) + c0;
    for (bg_dr = 0; bg_dr < th; bg_dr++) {
        for (bg_dc = 0; bg_dc < tw; bg_dc++) {
            if (bg_p0[bg_dc] != TILE_EMPTY) return 0;
        }
        bg_p0 += bg_stride;
    }
    return 1;
}

static void bg_stamp_rect(unsigned char r0, unsigned char c0, unsigned char tw, unsigned char th,
                          unsigned char base_tile, unsigned char pal) {
    bg_t = base_tile;
    bg_pp4 = (unsigned char)(pal << 2);
    for (bg_dr = 0; bg_dr < th; bg_dr++) {
        bg_pr = (unsigned char)(r0 + bg_dr);
        for (bg_dc = 0; bg_dc < tw; bg_dc++) {
            bg_pc = (unsigned char)(c0 + bg_dc);
            bg_pt = bg_t++;
            bg_put_fast();
        }
    }
}

/* Stamp ONE colossal 22x10 (176x80px) Mt. Fuji / Erupting Volcano behind the boss arena.
   Uses per-theme 64-tile Ward-compressed tilemap from src/fuji_map.h.
   If share_floor is set (boss floor sits on an odd screen row), uses Pal 1 on the
   very bottom row so the mountain base sits 100% flush on the boss floor with zero gap. */
static void bg_stamp_giant_fuji(unsigned char r0, unsigned char c0,
                                unsigned char ftheme, unsigned char share_floor) {
    unsigned char dr, dc, t;
    if (r0 < 2 || (unsigned int)r0 + FUJI_TH >= bg_nrows) return;
    if (c0 < 1 || (unsigned int)c0 + FUJI_TW >= bg_ncols) return;
    for (dr = 0; dr < FUJI_TH; dr++) {
        if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
        bg_pr = (unsigned char)(r0 + dr);
        bg_pp4 = (dr == (unsigned char)(FUJI_TH - 1) && share_floor) ? 4 : 8;
        for (dc = 0; dc < FUJI_TW; dc++) {
            t = fuji_maps[ftheme][dr][dc];
            if (t) {
                bg_pc = (unsigned char)(c0 + dc);
                bg_pt = t;
                bg_put_fast();
            }
        }
    }
}

/* Stamp 4x5 5-Story Pagoda (18 tiles: 0xAF..0xC0) */
static void bg_stamp_pagoda(unsigned char r0, unsigned char c0, unsigned char top_pal, unsigned char bot_pal) {
    bg_t = 0xAF;
    BG_PUT(r0, (unsigned char)(c0 + 1), bg_t++, top_pal);
    BG_PUT(r0, (unsigned char)(c0 + 2), bg_t++, top_pal);
    for (bg_dr = 1; bg_dr < 5; bg_dr++) {
        bg_pr = (unsigned char)(r0 + bg_dr);
        bg_pp4 = (bg_dr == 4) ? (unsigned char)(bot_pal << 2) : (unsigned char)(top_pal << 2);
        for (bg_dc = 0; bg_dc < 4; bg_dc++) {
            bg_pc = (unsigned char)(c0 + bg_dc);
            bg_pt = bg_t++;
            bg_put_fast();
        }
    }
}

/* Stamp 4x4 Large Sakura / Frost / Flaming / Celestial Tree (14 tiles: 0xD3..0xE0) */
static void bg_stamp_tree(unsigned char r0, unsigned char c0, unsigned char pal, unsigned char bot_pal) {
    bg_t = 0xD3;
    bg_pp4 = (unsigned char)(pal << 2);
    for (bg_dr = 0; bg_dr < 3; bg_dr++) {
        bg_pr = (unsigned char)(r0 + bg_dr);
        for (bg_dc = 0; bg_dc < 4; bg_dc++) {
            bg_pc = (unsigned char)(c0 + bg_dc);
            bg_pt = bg_t++;
            bg_put_fast();
        }
    }
    BG_PUT((unsigned char)(r0 + 3), (unsigned char)(c0 + 1), bg_t++, bot_pal);
    BG_PUT((unsigned char)(r0 + 3), (unsigned char)(c0 + 2), bg_t++, bot_pal);
}

/* Count solid floor tiles along row r from c0 for width w (ensures props/landmarks never float over pits) */
static unsigned char bg_solid_count(unsigned char r, unsigned char c0, unsigned char w) {
    unsigned char cnt = 0;
    if (r >= bg_nrows || (unsigned int)c0 + w >= bg_ncols) return 0;
    bg_p0 = bg_row_ptr(r) + c0;
    for (bg_dc = 0; bg_dc < w; bg_dc++) {
        bg_cur = bg_p0[bg_dc];
        if (BG_IS_SOLID(bg_cur)) cnt++;
    }
    return cnt;
}

extern unsigned char __fastcall__ bg_find_floor_b10(unsigned char col);
#define bg_find_flat_floor(c) bg_find_floor_b10(c)

static unsigned char bg_try_prop(unsigned char stage, unsigned char prop, unsigned char floor_r, unsigned char c,
                                 const BgRecipe *rec) {
    unsigned char share_floor = (unsigned char)((floor_r + ARENA_ROW_OFF) & 1);
    if (c & 1) c++;
    if (prop == PROP_PAGODA) {
        if (floor_r >= 8 && bg_solid_count(floor_r, c, 4) == 4 &&
            bg_rect_clear((unsigned char)(floor_r - 6), c, 4, 6)) {
            unsigned char tp = (stage <= 2) ? 2 : 0;
            bg_stamp_pagoda((unsigned char)(floor_r - 5), c, tp, share_floor ? 1 : tp);
            return 6;
        }
    } else if (prop == PROP_SHRINE) {
        if (floor_r >= 6 && bg_solid_count(floor_r, c, 6) == 6 &&
            bg_rect_clear((unsigned char)(floor_r - 4), c, 6, 4)) {
            bg_t = 0xC1;
            for (bg_dr = 0; bg_dr < 3; bg_dr++) {
                bg_pr = (unsigned char)(floor_r - 3 + bg_dr);
                /* Stage 3 Temple Hall: Pal 2 blue-teal temple_roof (rows 0..1) over Pal 0 shoji_wall (row 2)! */
                if (stage == 2 && bg_dr < 2) bg_pp4 = 8;
                else bg_pp4 = (bg_dr == 2 && share_floor) ? 4 : 0;
                for (bg_dc = 0; bg_dc < 6; bg_dc++) {
                    bg_pc = (unsigned char)(c + bg_dc);
                    bg_pt = bg_t++;
                    bg_put_fast();
                }
            }
            return 8;
        }
    } else if (prop == PROP_TREE) {
        if (floor_r >= 7 && bg_solid_count(floor_r, c, 4) == 4 &&
            bg_rect_clear((unsigned char)(floor_r - 5), c, 4, 5)) {
            bg_stamp_tree((unsigned char)(floor_r - 4), c, rec->tree_pal, share_floor ? 1 : rec->tree_pal);
            return 6;
        }
    } else if (prop == PROP_VILLAGE) {
        if (floor_r >= 5 && bg_solid_count(floor_r, c, 3) == 3 &&
            bg_rect_clear((unsigned char)(floor_r - 3), c, 3, 3)) {
            bg_t = 0xF5;
            for (bg_dr = 0; bg_dr < 2; bg_dr++) {
                bg_pr = (unsigned char)(floor_r - 2 + bg_dr);
                bg_pp4 = (unsigned char)(((bg_dr == 1 && share_floor) ? 1 : rec->vill_pal) << 2);
                for (bg_dc = 0; bg_dc < 3; bg_dc++) {
                    bg_pc = (unsigned char)(c + bg_dc);
                    bg_pt = bg_t++;
                    bg_put_fast();
                }
            }
            return 5;
        }
    } else if (prop == PROP_BONSAI) {
        if (floor_r >= 5 && bg_solid_count(floor_r, c, 2) == 2 &&
            bg_rect_clear((unsigned char)(floor_r - 3), c, 2, 3)) {
            unsigned char tp = (stage == 0 || stage == 2) ? 0 : ((stage == 1) ? 2 : 1);
            unsigned char bp = share_floor ? 1 : tp;
            BG_PUT((unsigned char)(floor_r - 2), c, 0xFB, tp);
            BG_PUT((unsigned char)(floor_r - 2), (unsigned char)(c + 1), 0xFC, tp);
            BG_PUT((unsigned char)(floor_r - 1), c, 0xFD, bp);
            BG_PUT((unsigned char)(floor_r - 1), (unsigned char)(c + 1), 0xFE, bp);
            return 4;
        }
    } else if (prop == PROP_LANTERN) {
        if (floor_r >= 5 && bg_solid_count(floor_r, c, 1) == 1 &&
            bg_rect_clear((unsigned char)(floor_r - 3), c, 1, 3)) {
            unsigned char lp = (stage == 1) ? 0 : ((stage == 2) ? 1 : 3);
            bg_pp4 = (unsigned char)(lp << 2);
            bg_pr = (unsigned char)(floor_r - 2); bg_pc = c; bg_pt = 0x7B; bg_put_fast();
            bg_pp4 = share_floor ? 4 : (unsigned char)(lp << 2);
            bg_pr = (unsigned char)(floor_r - 1); bg_pc = c; bg_pt = 0x7C; bg_put_fast();
            return 3;
        }
    } else if (prop == PROP_FENCE) {
        if (floor_r >= 4 && bg_solid_count(floor_r, c, 4) == 4 &&
            bg_rect_clear((unsigned char)(floor_r - 2), c, 4, 2)) {
            bg_pp4 = share_floor ? 4 : ((stage <= 2) ? 0 : 12);
            bg_pr = (unsigned char)(floor_r - 1);
            bg_pc = c; bg_pt = 0x7D; bg_put_fast();
            bg_pc = (unsigned char)(c + 1); bg_pt = 0x7E; bg_put_fast();
            bg_pc = (unsigned char)(c + 2); bg_pt = 0x7D; bg_put_fast();
            bg_pc = (unsigned char)(c + 3); bg_pt = 0x7E; bg_put_fast();
            return 5;
        }
    }
    return 0;
}

extern void __fastcall__ adv_nj_fill_b10(unsigned char stage);
extern unsigned char __fastcall__ adv_slope_ladder_probe_b10(void);

/* Normal Japan World (Levels 1-3) blazing-fast terrain auto-tiler (~2.5 frames total):
   1) ASM adv_nj_fill_b10 varies grass_01/02, dirt_fill_01/02, dirt_corner_l/r, stone_block_01/02,
      cleans row-0 ceiling beam on Levels 2-3, and strips legacy floating 0x8A sky triangles
   2) Single horizontal walk places 45-deg slopes (0x8C/0x8D) & Stage 2 steel spike palettes
   3) Stage 1 attribute-clean pit water_01/02 (0x1F) & Stage 2 climbable ladders (0x87) */
static void adv_nj_autotile_b10(unsigned char stage, unsigned char x_lim) {
    unsigned char prev_r = 0, cur_r;
    zp_tmp = bg_cmax;
    adv_nj_fill_b10(stage);
    if (stage == 1 || stage == 2) {
        /* Set row-0 ceiling beam & HUD divider attribute quadrants (bits 4..7) to Pal 0 warm timber */
        for (bg_dc = 0; bg_dc < 64; bg_dc++) adv_attrs[bg_dc] &= 0x0F;
    }
    if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();

    /* Single horizontal surface walk for slopes and Stage 2 iron spike Pal 1 */
    for (bg_dc = 6; bg_dc < (unsigned char)(x_lim - 4); bg_dc++) {
        if ((bg_dc & 31) == 0 && bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
        /* Fast path: stay at same floor row without rescanning column */
        if (prev_r && BG_IS_SOLID(bg_p0[bg_dc]) && bg_p1[bg_dc] == TILE_EMPTY) {
            cur_r = prev_r;
        } else {
            cur_r = bg_find_flat_floor(bg_dc);
            if (cur_r >= 10 && cur_r <= 23) {
                SET_FLAT_ROW(bg_p0, cur_r);
                SET_FLAT_ROW(bg_p1, (unsigned char)(cur_r - 1));
            }
        }
        if (cur_r >= 10 && cur_r <= 23) {
            if (prev_r && cur_r == (unsigned char)(prev_r - 1)) {
                /* 1-tile step UP left->right: slope_l (0x8C) at (prev_r-1, bg_dc-1) */
                BG_PUT((unsigned char)(prev_r - 1), (unsigned char)(bg_dc - 1), 0x8C, 1);
                if (stage == 0 && bg_row_ptr((unsigned char)(prev_r - 1))[(unsigned char)(bg_dc - 1)] == 0x8C) {
                    bg_row_ptr(prev_r)[(unsigned char)(bg_dc - 1)] = TILE_STONE;
                }
                cur_r = 0;
            } else if (prev_r && cur_r == (unsigned char)(prev_r + 1)) {
                /* 1-tile step DOWN left->right: slope_r (0x8D) at (cur_r-1, bg_dc) */
                BG_PUT((unsigned char)(cur_r - 1), bg_dc, 0x8D, 1);
                if (stage == 0 && bg_row_ptr((unsigned char)(cur_r - 1))[bg_dc] == 0x8D) {
                    bg_row_ptr(cur_r)[bg_dc] = TILE_STONE;
                }
                cur_r = 0;
            } else if (stage == 1) {
                bg_cur = bg_p1[bg_dc];
                if (bg_cur == TILE_SPIKE_UP || bg_cur == TILE_SPIKE_DN) {
                    bg_q = (unsigned char)(flat_qhi[(unsigned char)(cur_r - 1)] | ((bg_dc & 2) >> 1));
                    SET_FLAT_AP((unsigned char)(cur_r - 1), bg_dc);
                    *bg_ap = (unsigned char)((*bg_ap & q_inv[bg_q]) | q_val[4 | bg_q]);
                }
            }
        }
        prev_r = cur_r;
    }

    /* 2. Stage 1: Animated water_01/02 (0x1F, Pal 2) in attribute-clean 2-col pit troughs
       (checks even pairs so Pal 2 never bleeds onto adjacent dirt walls, and sets BOTH row 24 & 25!) */
    if (stage == 0) {
        SET_FLAT_ROW(bg_p0, 23);
        SET_FLAT_ROW(bg_p1, 24);
        SET_FLAT_ROW(bg_p2, 25);
        for (bg_dc = 4; (unsigned char)(bg_dc + 1) < x_lim; bg_dc = (unsigned char)(bg_dc + 2)) {
            bg_c0 = (unsigned char)(bg_dc + 1);
            if (bg_p1[bg_dc] == TILE_EMPTY && bg_p2[bg_dc] == TILE_EMPTY &&
                bg_p1[bg_c0] == TILE_EMPTY && bg_p2[bg_c0] == TILE_EMPTY &&
                !BG_IS_SOLID(bg_p0[bg_dc]) && !BG_IS_SOLID(bg_p0[bg_c0])) {
                bg_q = (unsigned char)(flat_qhi[24] | ((bg_dc & 2) >> 1));
                SET_FLAT_AP(24, bg_dc);
                *bg_ap = (unsigned char)((*bg_ap & q_inv[bg_q]) | q_val[8 | bg_q]);
                bg_q = (unsigned char)(flat_qhi[25] | ((bg_dc & 2) >> 1));
                SET_FLAT_AP(25, bg_dc);
                *bg_ap = (unsigned char)((*bg_ap & q_inv[bg_q]) | q_val[8 | bg_q]);
                bg_p1[bg_dc] = TILE_ICICLE_DN;
                bg_p2[bg_dc] = TILE_ICICLE_DN;
                bg_p1[bg_c0] = TILE_ICICLE_DN;
                bg_p2[bg_c0] = TILE_ICICLE_DN;
            }
        }
    }

    /* 3. Stage 2: Climbable wooden ladders (0x87, Pal 0) linking solid ground to wood_plank ledges */
    if (stage == 1) {
        bg_want = 0; bg_sr = 0;
        for (bg_dc = 12; bg_dc < (unsigned char)(x_lim - 6) && bg_want < 6; bg_dc++) {
            if (bg_dc < (unsigned char)(bg_sr + 18)) continue;
            for (bg_dr = 9; bg_dr < 20; bg_dr++) {
                SET_FLAT_ROW(bg_p0, bg_dr);
                if (bg_p0[bg_dc] == TILE_BRIDGE && bg_p0[(unsigned char)(bg_dc - 1)] == TILE_BRIDGE) {
                    bg_r0 = (unsigned char)(bg_dr + 1);
                    while (bg_r0 < 24) {
                        SET_FLAT_ROW(bg_p2, bg_r0);
                        if (bg_p2[bg_dc] != TILE_EMPTY) break;
                        bg_r0++;
                    }
                    if (bg_r0 >= (unsigned char)(bg_dr + 3) && bg_r0 <= (unsigned char)(bg_dr + 6) &&
                        BG_IS_SOLID(bg_p2[bg_dc])) {
                        bg_pp4 = 0; bg_pt = TILE_SHOJI; bg_pc = bg_dc;
                        for (bg_c0 = (unsigned char)(bg_dr + 1); bg_c0 < bg_r0; bg_c0++) {
                            bg_pr = bg_c0;
                            bg_put_fast();
                        }
                        bg_sr = bg_dc;
                        bg_want++;
                        break;
                    }
                }
            }
        }
    }
}

void adv_paint_backdrop_b10(unsigned char stage) {
    const BgRecipe *rec;
    unsigned char r, c, x_lim, p_idx, step, run_len, want_p, f_r, cur_t;
    unsigned char *rp;
    unsigned char props[4];

    if (stage >= ADV_STAGE_COUNT) stage = 0;
    /* Preserve full-screen Gashadokuro (Stage 7 Z1) and Yamata-no-Orochi (Stage 8 Z1) BG banks */
    if ((stage == 6 || stage == 7) && !adv.has_portal) return;

    bg_ncols  = adv.cols;
    bg_nrows  = adv.rows;
    bg_rmax   = (unsigned char)(bg_nrows - 1);
    bg_cmax   = (unsigned char)(bg_ncols - 1);
    bg_tall   = (bg_nrows > 26);
    bg_wide   = (bg_ncols > 64);
    bg_stride = !bg_tall ? 256U : (bg_wide ? 128U : 64U);
    rec       = &bg_recipes[stage];

    props[0] = rec->prop0;
    props[1] = rec->prop1;
    props[2] = rec->prop2;
    props[3] = rec->prop3;

    /* Keep grounded clutter out of the boss arena on Zone 1, and clear of portal on Zone 0 */
    if (!adv.has_portal && adv.boss_col > 6) {
        x_lim = (unsigned char)(adv.boss_col - 2);
    } else {
        x_lim = (bg_ncols > 8) ? (unsigned char)(bg_ncols - 6) : bg_ncols;
    }

    /* === PASS 0: Normal Japan World (Levels 1-3) Auto-Tiling, Slopes, Water & Ladders === */
    if (stage <= 2 && !bg_tall) {
        adv_nj_autotile_b10(stage, x_lim);
    }

    /* === PASS 1: Grounded Midground Props (planted on real flat floor segments) === */
    p_idx = (unsigned char)((stage + adv.zone) & 3);
    if (!bg_tall) {
        c = 6;
        while (c < (unsigned char)(x_lim - 6)) {
            if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
            f_r = bg_find_floor_b10(c);
            if (f_r >= 8) {
                ((unsigned char *)&bg_p2)[0] = c;
                ((unsigned char *)&bg_p2)[1] = (unsigned char)(0x60 + f_r);
                run_len = 0;
                while (run_len < 8 && (unsigned char)(c + run_len) < x_lim &&
                       BG_IS_SOLID(bg_p2[run_len])) {
                    run_len++;
                }
                if (run_len >= 4) {
                    want_p = props[p_idx & 3];
                    step = bg_try_prop(stage, want_p, f_r, c, rec);
                    if (!step && want_p != PROP_LANTERN) {
                        step = bg_try_prop(stage, PROP_BONSAI, f_r, c, rec);
                    }
                    if (!step) {
                        step = bg_try_prop(stage, PROP_LANTERN, f_r, c, rec);
                    }
                    if (step) {
                        unsigned char gap = (stage == 1 || stage == 2) ? 5 : 9;
                        p_idx++;
                        if (c >= (unsigned char)(x_lim - step - gap - 4)) break;
                        c = (unsigned char)(c + step + gap);
                        continue;
                    }
                }
            }
            c = (unsigned char)(c + 4);
        }
        /* Post-prop surface accents: flowers/sakura bush (Lv1) & shrine markers/lanterns (Lv3) */
        if (stage == 0 || stage == 2) {
            for (bg_dc = 9; bg_dc < (unsigned char)(x_lim - 4); bg_dc = (unsigned char)(bg_dc + 12)) {
                f_r = bg_find_floor_b10(bg_dc);
                if (f_r >= 10 && f_r <= 23) {
                    bg_pr = (unsigned char)(f_r - 1); bg_pc = bg_dc;
                    if (stage == 0) {
                        bg_pt = (bg_dc & 4) ? ((bg_dc & 8) ? 0x8F : 0x90) : 0x8E;
                        bg_pp4 = (bg_dc & 4) ? 0 : 12;
                    } else {
                        bg_pt = (bg_dc & 4) ? TILE_LANTERN : TILE_BAMBOO_LF;
                        bg_pp4 = (bg_dc & 4) ? 0 : 4;
                    }
                    bg_put_fast();
                }
            }
        }
    } else {
        /* Tall / 2D hybrid stages: scan open outdoor ledges at multiple altitudes */
        for (r = 10; r < (unsigned char)(bg_nrows - 3); r = (unsigned char)(r + 3)) {
            if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
            rp = bg_row_ptr(r);
            c = 4;
            while (c < (unsigned char)(bg_ncols - 6)) {
                cur_t = rp[c];
                if (BG_IS_SOLID(cur_t) && *(rp - bg_stride + c) == TILE_EMPTY) {
                    run_len = 0;
                    while (run_len < 6 && (unsigned char)(c + run_len) < bg_ncols &&
                           BG_IS_SOLID(rp[(unsigned char)(c + run_len)])) {
                        run_len++;
                    }
                    if (run_len >= 4) {
                        step = bg_try_prop(stage, props[p_idx & 3], r, c, rec);
                        if (!step) step = bg_try_prop(stage, PROP_LANTERN, r, c, rec);
                        if (step) {
                            p_idx++;
                            if (c >= (unsigned char)(bg_ncols - step - 12)) break;
                            c = (unsigned char)(c + step + 6);
                            continue;
                        }
                    }
                }
                c = (unsigned char)(c + 2);
            }
        }
    }

    /* === PASS 2: ONE Colossal 22x10 Mt. Fuji / Volcano Behind the Boss Arena ===
       Plus ground-anchored distant mountain ranges along the pre-boss travel path. */
    if (!adv.has_portal) {
        unsigned char view_c = (unsigned char)(((unsigned int)adv.boss_col + 32 > bg_ncols)
                                               ? (bg_ncols - 32) : adv.boss_col);
        unsigned char fc = (unsigned char)((view_c + 5) & 0xFE);
        unsigned char b_floor = 0;
        /* Clear legacy floating TILE_MOUNT placeholders inside the boss arena so
           our colossal Mt. Fuji stands alone as the boss backdrop. */
        {
            unsigned char mr, mc;
            unsigned char c_end = (unsigned char)(((unsigned int)view_c + 32 > bg_ncols)
                                                  ? bg_ncols : (view_c + 32));
            for (mr = 2; mr < bg_nrows; mr++) {
                rp = bg_row_ptr(mr);
                for (mc = view_c; mc < c_end; mc++) {
                    if (rp[mc] == TILE_MOUNT) rp[mc] = TILE_EMPTY;
                }
            }
        }
        if (!bg_tall) {
            /* Flat boss arena: scan up from bottom at center of boss screen for arena floor */
            signed char sr_i;
            unsigned char mid_c = (unsigned char)(fc + (FUJI_TW >> 1));
            for (sr_i = (signed char)(bg_nrows - 1); sr_i >= 8; sr_i--) {
                unsigned char rr = (unsigned char)sr_i;
                SET_FLAT_ROW(bg_p0, rr);
                if (BG_IS_SOLID(bg_p0[mid_c])) {
                    SET_FLAT_ROW(bg_p1, (unsigned char)(rr - 1));
                    if (!BG_IS_SOLID(bg_p1[mid_c])) {
                        b_floor = rr;
                        break;
                    }
                }
            }
            if (!b_floor) b_floor = 22;
        } else {
            /* Tall boss arena: scan down from row 3 at boss_col+4 (matching adv_load.c) */
            unsigned char bc = ((unsigned int)adv.boss_col + 4 < bg_ncols)
                               ? (unsigned char)(adv.boss_col + 4) : (unsigned char)(bg_ncols - 1);
            for (r = 3; r < bg_nrows; r++) {
                rp = bg_row_ptr(r);
                if (BG_IS_SOLID(rp[bc])) {
                    b_floor = r;
                    break;
                }
            }
            if (!b_floor) b_floor = 20;
        }
        {
            unsigned char r0 = (b_floor > (unsigned char)(FUJI_TH + 2))
                               ? (unsigned char)(b_floor - FUJI_TH) : 2;
            unsigned char share_f = (unsigned char)((b_floor + ARENA_ROW_OFF) & 1);
            bg_stamp_giant_fuji(r0, fc, stage_fuji_theme[stage], share_f);
        }
    }

    if (!bg_tall) {
        if (rec->flags & BG_F_MTNS) {
            /* Ground-anchored 6x2 distant scenery strips (rice paddies/crops on Lv1,
               rice terraces & bamboo hills on Lv2, distant shrines on Lv3). */
            bg_sr = (stage == 0) ? 4 : 8;
            bg_r0 = (stage == 0) ? 14 : 8;
            bg_t = 1;
            for (c = 2; c + 6 < x_lim; c = (unsigned char)(c + bg_r0)) {
                if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
                f_r = bg_find_flat_floor((unsigned char)(c + 3));
                if (f_r < 12) continue;
                bg_want = (unsigned char)((f_r + ARENA_ROW_OFF) & 1);
                if (bg_want && stage > 2) continue;
                r = (unsigned char)(f_r - 2);
                if (bg_solid_count(f_r, c, 6) != 6 || !bg_rect_clear(r, c, 6, 2)) continue;
                bg_pp4 = bg_sr;
                if (!bg_want) {
                    bg_put2x2_flat(r, c, 0xE1, 0xE7);
                    bg_put2x2_flat(r, (unsigned char)(c + 2), 0xE3, 0xE9);
                    bg_put2x2_flat(r, (unsigned char)(c + 4), 0xE5, 0xEB);
                } else {
                    bg_pr = r;
                    for (bg_dc = 0; bg_dc < 6; bg_dc++) {
                        bg_pc = (unsigned char)(c + bg_dc);
                        bg_pt = (unsigned char)(0xE1 + bg_dc);
                        bg_put_fast();
                    }
                    SET_FLAT_ROW(bg_p1, (unsigned char)(r + 1));
                    for (bg_dc = 0; bg_dc < 6; bg_dc++) {
                        bg_p1[(unsigned char)(c + bg_dc)] = (unsigned char)(0xE7 + bg_dc);
                    }
                }
            }
        }

        if (rec->flags & BG_F_PMIST) {
            unsigned char hr = rec->hor_r;
            if ((hr + ARENA_ROW_OFF) & 1) hr--;
            bg_pr = (unsigned char)(hr - 1);
            bg_pt = 0x90;
            bg_pp4 = 8;
            for (c = 2; c < (unsigned char)(bg_ncols - 2); c++) {
                bg_pc = c;
                bg_put_fast();
            }
        }
    }

    /* === PASS 3: Sky Layer ===
       Moving sky clouds are now rendered as smooth multi-layer OAM_BEHIND parallax
       sprites in adv_clouds_oam_b10() (100% static when standing still, silky 0.25x
       and 0.50x parallax when moving). On Sky stages (6 & 12), 0xED..0xF4 are
       static floating celestial shrine islands in the background. */
    if ((rec->flags & BG_F_CLOUDS) && (stage == 5 || stage == 11)) {
        if (!bg_tall) {
            unsigned char alt = 0;
            c = (unsigned char)(6 + ((stage << 2) & 6));
            if (c & 1) c++;
            while (c < (unsigned char)(bg_ncols - 6)) {
                if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
                r = (alt & 1) ? 5 : 3;
                if (bg_rect_clear(r, c, 4, 2)) {
                    bg_pp4 = 8;
                    bg_t = 1;
                    bg_put2x2_flat(r, c, 0xED, 0xF1);
                    bg_put2x2_flat(r, (unsigned char)(c + 2), 0xEF, 0xF3);
                }
                alt++;
                if (c >= (unsigned char)(bg_ncols - 24)) break;
                c = (unsigned char)(c + 18);
            }
        } else {
            unsigned char cr_max = (unsigned char)(bg_nrows - 12);
            for (r = 3; r < cr_max; r = (unsigned char)(r + 12)) {
                if ((r + ARENA_ROW_OFF) & 1) r++;
                c = (unsigned char)(6 + (((r + (r << 1)) + (stage << 2)) & 10));
                if (c & 1) c++;
                while (c < (unsigned char)(bg_ncols - 6)) {
                    if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
                    if (bg_rect_clear(r, c, 4, 2)) {
                        bg_stamp_rect(r, c, 4, 2, 0xED, 2);
                    }
                    if (c >= (unsigned char)(bg_ncols - 24)) break;
                    c = (unsigned char)(c + 18);
                }
            }
        }
    }

    if (rec->flags & BG_F_PWISPS) {
        unsigned char max_r = bg_tall ? (unsigned char)(bg_nrows - 6) : 11;
        bg_pp4 = 8;
        for (r = 3; r < max_r; r = (unsigned char)(r + 6)) {
            if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
            if ((r + ARENA_ROW_OFF) & 1) r++;
            for (c = 4; c < (unsigned char)(bg_ncols - 4); c = (unsigned char)(c + 8)) {
                bg_pr = r; bg_pc = c; bg_pt = 0x8E; bg_put_fast();
                bg_pr = (unsigned char)(r + 1); bg_pc = (unsigned char)(c + 1); bg_pt = 0x8F; bg_put_fast();
            }
        }
    }
}

/* Impact VFX kind per puff slot (ADV_BSS / WRAM — zero impact on main BSS layout) */
unsigned char puff_pal[MAX_PUFFS];
/* Adventure creeping bramble world coords & pending spawn flag (ADV_BSS) */
static unsigned int adv_br_wx[MAX_BRAMBLES];
static unsigned int adv_br_wy[MAX_BRAMBLES];
unsigned char adv_br_pend;

/* === TowerFall Special Arrow Mechanics Helpers (PRG10) === */

static void put_bramble_slot_b10(unsigned char bx, unsigned char by, unsigned char owner) {
    unsigned char i, best = 0, min_t = 255;
    for (i = 0; i < MAX_BRAMBLES; i++) {
        if (br_tmr[i] == 0) { best = i; break; }
        if (br_tmr[i] < min_t) { min_t = br_tmr[i]; best = i; }
    }
    if (br_tmr[best] == 0) br_active_cnt++;
    br_x[best] = bx;
    br_y[best] = by;
    br_tmr[best] = 180;
    br_owner[best] = owner;
}

void spawn_bramble_b10(unsigned char bx, unsigned char by, unsigned char owner) {
    put_bramble_slot_b10(bx, by, owner);
    /* TowerFall creeping vines: spread left & right along supported surfaces */
    if (bx >= 22 && col_at_px((unsigned char)(bx - 12), by) < COL_SOLID &&
        col_at_px((unsigned char)(bx - 12), (unsigned char)(by + 10)) >= COL_ONEWAY) {
        put_bramble_slot_b10((unsigned char)(bx - 12), by, owner);
    }
    if (bx <= 232 && col_at_px((unsigned char)(bx + 12), by) < COL_SOLID &&
        col_at_px((unsigned char)(bx + 12), (unsigned char)(by + 10)) >= COL_ONEWAY) {
        put_bramble_slot_b10((unsigned char)(bx + 12), by, owner);
    }
    SPAWN_VFX((unsigned char)(bx + 4), (unsigned char)(by + 2), VFX_BRAMB_SPROUT, 10);
}

static void range_hit_targets_aoe_b10(unsigned char bx, unsigned char by, unsigned char rad) {
    unsigned char j;
    if (game_mode != MODE_RANGE || trials_rem == 0) return;
    for (j = 0; j < MAX_TARGETS; j++) {
        if (tr_alive[j] && ABS_DIFF_LT(tr_x[j], bx, rad) && ABS_DIFF_LT(tr_y[j], by, rad)) {
            tr_alive[j] = 0;
            trials_rem--;
            hud_dirty |= 0x40;
            SPAWN_PARTICLE((unsigned char)(tr_x[j] - 4), (unsigned char)(tr_y[j] - 4), SPR_BLAST, 3);
        }
    }
}

unsigned char bolt_zap_b10(unsigned char bx, unsigned char by,
                           unsigned char owner, unsigned char age,
                           unsigned char is_teams) {
    unsigned char j, mask = 0;
    range_hit_targets_aoe_b10(bx, by, 26);
    for (j = 0; j < MAX_PLAYERS; j++) {
        if (p_active[j] && p_alive[j] && p_invuln[j] == 0 &&
            !(j == owner && age < 8) &&
            !(is_teams && !((owner ^ j) & 1) && j != owner) &&
            ABS_DIFF_LT(p_px[j] + 6, bx, 18) &&
            ABS_DIFF_LT(p_py[j] + 7, by, 18)) {
            mask |= (unsigned char)(1 << j);
        }
    }
    return mask;
}

static void crack_at_b10(unsigned char px, unsigned char py) {
    unsigned char col, row;
    unsigned int off;
    if (py < ARENA_Y_TOP || py >= 232) return;
    col = px >> 3;
    row = (unsigned char)((py - ARENA_Y_TOP) >> 3);
    off = ((unsigned int)row << 5) + col;
    if (arena_map[off] != COL_CRACKED) return;
    arena_map[off] = COL_EMPTY;
    if (tile_upd_cnt < 4) {
        tile_upd_adr[tile_upd_cnt++] = NTADR_A(col, row + ARENA_ROW_OFF);
    }
    hud_dirty |= 0x80;
    SPAWN_PARTICLE((unsigned char)(col << 3), (unsigned char)((row << 3) + ARENA_Y_TOP), SPR_PUFF_S, 1);
}

unsigned char bomb_detonate_b10(unsigned char bx, unsigned char by) {
    unsigned char k, mask = 0;
    SPAWN_VFX(bx, by, VFX_BOMB, 20);
    crack_at_b10(bx, by);
    if (bx < 248) crack_at_b10((unsigned char)(bx + 8), by);
    if (bx >= 8) crack_at_b10((unsigned char)(bx - 8), by);
    if (by < 224) crack_at_b10(bx, (unsigned char)(by + 8));
    if (by >= ARENA_Y_TOP + 8) crack_at_b10(bx, (unsigned char)(by - 8));
    shake_tmr = 8;
    range_hit_targets_aoe_b10(bx, by, 28);
    for (k = 0; k < MAX_PLAYERS; k++) {
        if (p_active[k] && p_alive[k] && p_invuln[k] == 0 &&
            ABS_DIFF_LT(p_px[k] + 6, bx, 22) && ABS_DIFF_LT(p_py[k] + 7, by, 22)) {
            mask |= (unsigned char)(1 << k);
        }
    }
    return mask;
}

void step_range_b10(void) {
    static const unsigned char r_px[5]  = { 44, 76, 124, 172, 188 };
    static const unsigned char r_py[5]  = { 212, 188, 212, 188, 212 };
    static const unsigned char r_pup[5] = { PUP_BOMB, PUP_BOLT, PUP_RICOCHET, PUP_DRILL, PUP_BRAMBLE };
    static const unsigned char r_cc[4]  = { 10, 10, 21, 21 };
    static const unsigned char r_cr[4]  = { 14, 15, 14, 15 };
    unsigned char i, j;

    if (pup_tmr[0] > 0) pup_tmr[0]--;

    /* 1. Walk/jump over any of the 5 permanent arrow upgrade pedestals to equip & refill */
    if (p_alive[0]) {
        for (i = 0; i < 5; i++) {
            unsigned char arr = (unsigned char)(i + 1);
            if (ABS_DIFF_LT(p_px[0] + 2, r_px[i], 11) && ABS_DIFF_LT(p_py[0] + 3, r_py[i], 14)) {
                if (p_arrtype[0] != arr || (pup_tmr[0] == 0 && p_ammo[0] < MAX_AMMO)) {
                    p_arrtype[0] = arr;
                    p_spec_cnt[0] = MAX_AMMO;
                    p_ammo[0] = MAX_AMMO;
                    pup_tmr[0] = 24;
                    pup_msg_id = r_pup[i];
                    pup_msg_p = 0;
                    pup_msg_tmr = 90;
                    hud_dirty |= 0x41;
                    SPAWN_PARTICLE(r_px[i], r_py[i], SPR_SPARK, 3);
                    bank_sfx(SFX_POWERUP);
                }
            }
        }
    }

    /* 2. SELECT shortcut cycles arrow types (NORMAL -> BOMB -> BOLT -> PRISM -> DRILL -> BRAMBLE) */
    if ((pad_trig[0] & PAD_SELECT) && !(pad_cur[0] & PAD_START)) {
        unsigned char nxt = (unsigned char)(p_arrtype[0] + 1);
        if (nxt > ARR_BRAMBLE) nxt = ARR_NORMAL;
        p_arrtype[0] = nxt;
        p_ammo[0] = MAX_AMMO;
        p_spec_cnt[0] = nxt ? MAX_AMMO : 0;
        if (nxt > 0) {
            pup_msg_id = r_pup[nxt - 1];
            pup_msg_p = 0;
            pup_msg_tmr = 75;
        }
        hud_dirty |= 0x41;
        bank_sfx(SFX_POWERUP);
    }

    /* 3. Auto-refill quiver so player can keep practicing uninterrupted */
    if (p_ammo[0] == 0) {
        pup_tmr[1]++;
        if (pup_tmr[1] >= 24) {
            pup_tmr[1] = 0;
            p_ammo[0] = MAX_AMMO;
            p_spec_cnt[0] = p_arrtype[0] ? MAX_AMMO : 0;
            hud_dirty |= 1;
        }
    } else {
        pup_tmr[1] = 0;
    }

    /* 4. Flying arrows vs Targets (triggering full TowerFall special-arrow effects!) */
    if (trials_rem > 0) {
        for (i = 0; i < MAX_ARROWS; i++) {
            if (a_state[i] != ARROW_FLYING) continue;
            for (j = 0; j < MAX_TARGETS; j++) {
                if (tr_alive[j] && ABS_DIFF_LT(a_px[i], tr_x[j], 9) && ABS_DIFF_LT(a_py[i], tr_y[j], 9)) {
                    unsigned char k = a_kind[i];
                    tr_alive[j] = 0;
                    trials_rem--;
                    hud_dirty |= 0x40;
                    SPAWN_PARTICLE((unsigned char)(tr_x[j] - 4), (unsigned char)(tr_y[j] - 4), SPR_BLAST, 3);
                    if (k == ARR_BOMB) {
                        a_state[i] = ARROW_FREE;
                        a_kind[i] = ARR_NORMAL;
                        bomb_detonate_b10(a_px[i], a_py[i]);
                        bank_sfx(SFX_BOMB);
                    } else if (k == ARR_BOLT) {
                        SPAWN_VFX(a_px[i], a_py[i], VFX_BOLT, 15);
                        range_hit_targets_aoe_b10(a_px[i], a_py[i], 26);
                        bank_sfx(SFX_POWERUP);
                    } else if (k == ARR_BRAMBLE) {
                        spawn_bramble_b10((unsigned char)(tr_x[j] - 4), (unsigned char)(tr_y[j] - 2), 0);
                        a_kind[i] = ARR_NORMAL;
                        bank_sfx(SFX_POWERUP);
                    } else if (k == ARR_LASER) {
                        SPAWN_VFX(a_px[i], a_py[i], VFX_PRISM_BOUNCE, 10);
                        bank_sfx(SFX_POWERUP);
                    } else {
                        bank_sfx(SFX_POWERUP);
                    }
                    break;
                }
            }
        }
        /* Active Brambles also destroy any targets they creep into */
        if (br_active_cnt > 0 && trials_rem > 0) {
            for (i = 0; i < MAX_BRAMBLES; i++) {
                if (!br_tmr[i]) continue;
                for (j = 0; j < MAX_TARGETS; j++) {
                    if (tr_alive[j] && ABS_DIFF_LT(br_x[i] + 4, tr_x[j], 14) &&
                        ABS_DIFF_LT(br_y[i] + 4, tr_y[j], 14)) {
                        tr_alive[j] = 0;
                        trials_rem--;
                        hud_dirty |= 0x40;
                        SPAWN_PARTICLE((unsigned char)(tr_x[j] - 4), (unsigned char)(tr_y[j] - 4), SPR_PUFF_L, 2);
                        bank_sfx(SFX_BREAK);
                    }
                }
            }
        }
    } else {
        /* 5. All 6 targets cleared -> chime & auto-respawn all targets + cracked blocks! */
        trials_sub++;
        if (trials_sub == 1) bank_sfx(SFX_WIN);
        if (trials_sub >= 45) {
            trials_sub = 0;
            for (j = 0; j < MAX_TARGETS; j++) {
                tr_alive[j] = 1;
                SPAWN_PARTICLE((unsigned char)(tr_x[j] - 4), (unsigned char)(tr_y[j] - 4), SPR_SPARK, 3);
            }
            for (j = 0; j < 4; j++) {
                arena_map[((unsigned int)r_cr[j] << 5) + r_cc[j]] = COL_CRACKED;
            }
            trials_rem = MAX_TARGETS;
            hud_dirty |= 0x60;
        }
    }
}

static void adv_put_bramble_b10(unsigned int wx, unsigned int wy) {
    unsigned char i, best = 0, min_t = 255;
    for (i = 0; i < MAX_BRAMBLES; i++) {
        if (br_tmr[i] == 0) { best = i; break; }
        if (br_tmr[i] < min_t) { min_t = br_tmr[i]; best = i; }
    }
    if (br_tmr[best] == 0) br_active_cnt++;
    adv_br_wx[best] = wx;
    adv_br_wy[best] = wy;
    br_x[best] = adv_clip_sx(wx, adv.cam_x);
    br_y[best] = adv_clip_sy(wy, adv.cam_y);
    br_tmr[best] = 180;
}

/* Angled 45-degree slope collision (0x8C slope_l /, 0x8D slope_r \) & Stage 2 climbable ladders (0x87).
   Reuses existing bg_* static scratch vars (0 new ADV_BSS bytes). */
static void adv_slope_ladder_b10(void) {
    if (adv.stage > 2 || adv.rows > 26 || !p_alive[0] || adv.clear) return;

    bg_aidx = adv.px + (PLR_W >> 1);
    bg_pc = (unsigned char)(bg_aidx >> 3);
    if (bg_pc >= adv.cols) return;

    /* 1. Angled slope collision on 0x8C (slope_l /) and 0x8D (slope_r \) */
    bg_sr = (unsigned char)(adv.py + PLR_H);
    if (p_vy[0] >= 0 && bg_sr >= ARENA_Y_TOP && bg_sr < 232) {
        bg_pr = (unsigned char)((bg_sr - ARENA_Y_TOP) >> 3);
        if (bg_pr < 26) {
            bg_t = bg_row_ptr(bg_pr)[bg_pc];
            if (bg_t != 0x8C && bg_t != 0x8D && bg_pr > 0) {
                bg_cur = bg_row_ptr((unsigned char)(bg_pr - 1))[bg_pc];
                if (bg_cur == 0x8C || bg_cur == 0x8D) { bg_pr--; bg_t = bg_cur; }
            }
            if (bg_t == 0x8C || bg_t == 0x8D) {
                bg_c0 = (unsigned char)(bg_aidx & 7);
                bg_want = (unsigned char)(ARENA_Y_TOP + (bg_pr << 3) +
                          ((bg_t == 0x8C) ? (unsigned char)(7 - bg_c0) : bg_c0));
                if ((unsigned char)(bg_sr + 2) >= bg_want) {
                    adv.py = (unsigned int)(unsigned char)(bg_want - PLR_H);
                    p_suby[0] = 0; p_vy[0] = 0; p_ground[0] = 1;
                    p_py[0] = (unsigned char)adv.py;
                }
            }
        }
    }

    /* 2. Stage 2 climbable ladder (TILE_SHOJI 0x87 in Bank 46) */
    if (adv.stage == 1 && !(pad_trig[0] & PAD_A)) {
        bg_pr = (unsigned char)((adv.py + 7 - ARENA_Y_TOP) >> 3);
        bg_r0 = (unsigned char)((bg_sr - ARENA_Y_TOP) >> 3);
        bg_cur = ((bg_pr < 26 && bg_row_ptr(bg_pr)[bg_pc] == TILE_SHOJI) ||
                  (bg_r0 < 26 && bg_row_ptr(bg_r0)[bg_pc] == TILE_SHOJI)) ? 1 : 0;
        if (bg_cur) {
            if (pad_cur[0] & PAD_UP) {
                if (adv.py > ARENA_Y_TOP + 2 && !BG_IS_SOLID(bg_row_ptr((unsigned char)((adv.py - 2 - ARENA_Y_TOP) >> 3))[bg_pc])) {
                    adv.py -= 2;
                }
                p_vy[0] = 0; p_ground[0] = 1; p_py[0] = (unsigned char)adv.py;
            } else if (pad_cur[0] & PAD_DOWN) {
                bg_pr = (unsigned char)((bg_sr + 2 - ARENA_Y_TOP) >> 3);
                if (bg_pr < 25 && !BG_IS_SOLID(bg_row_ptr(bg_pr)[bg_pc])) {
                    adv.py += 2; p_drop[0] = 4;
                }
                p_vy[0] = 0; p_ground[0] = 1; p_py[0] = (unsigned char)adv.py;
            } else if (p_vy[0] > 0 && !p_ground[0]) {
                p_vy[0] = 0; p_ground[0] = 1;
            }
        }
    }
}

static void adv_step_brambles_body_b10(void) {
    unsigned char i, k, bcnt = 0;
    unsigned int cam0 = adv.cam_x, cam1 = adv.cam_y;

    if (adv_br_pend) {
        adv_br_pend = 0;
        for (i = 0; i < MAX_ARROWS; i++) {
            if (a_state[i] == ARROW_STUCK && a_kind[i] == ARR_BRAMBLE) {
                unsigned int wx = adv_ax[i], wy = adv_ay[i];
                adv_put_bramble_b10(wx, wy);
                if (wx >= 20 && adv_col_at(wx - 12, wy) < COL_SOLID &&
                    adv_col_at(wx - 12, wy + 10) >= COL_ONEWAY) {
                    adv_put_bramble_b10(wx - 12, wy);
                }
                if (adv_col_at(wx + 12, wy) < COL_SOLID &&
                    adv_col_at(wx + 12, wy + 10) >= COL_ONEWAY) {
                    adv_put_bramble_b10(wx + 12, wy);
                }
                if (!adv.boss_lock && (unsigned int)(wx - cam0) < 248 && (unsigned int)(wy - cam1) < 228) {
                    SPAWN_VFX((unsigned char)(wx - cam0), (unsigned char)(wy - cam1), VFX_BRAMB_SPROUT, 10);
                }
                a_kind[i] = ARR_NORMAL;
                if (a_age[i] == 254) a_state[i] = ARROW_FREE;
            }
        }
    }

    if (!br_active_cnt) return;
    for (i = 0; i < MAX_BRAMBLES; i++) {
        if (!br_tmr[i]) continue;
        br_tmr[i]--;
        br_x[i] = adv_clip_sx(adv_br_wx[i], cam0);
        br_y[i] = adv_clip_sy(adv_br_wy[i], cam1);
        if (!br_tmr[i]) {
            if (!adv.boss_lock && br_x[i] < 248 && br_y[i] < 228) {
                SPAWN_VFX(br_x[i], br_y[i], VFX_BRAMB_DESP, 12);
            }
            continue;
        }
        bcnt++;
        if (!adv.boss_lock && !((i ^ frame_cnt) & 1)) {
            for (k = 0; k < MAX_ADV_ENEMIES; k++) {
                if (adv.en_type[k] == EN_NONE) continue;
                if ((unsigned int)(adv_br_wx[i] + 14 - adv.en_x[k]) <= 28 &&
                    ABS_DIFF16_LT(adv_br_wy[i], adv.en_y[k] + 4, 14)) {
                    adv.en_type[k] = EN_NONE;
                    adv_spawn_particle(adv.en_x[k], adv.en_y[k], SPR_PUFF_L, 2);
                    bank_sfx(SFX_BREAK);
                }
            }
        }
    }
    br_active_cnt = bcnt;
}

void adv_step_brambles_b10(void) {
    if (adv_slope_ladder_probe_b10()) adv_slope_ladder_b10();
    if (!br_active_cnt && !adv_br_pend) return;
    adv_step_brambles_body_b10();
}
