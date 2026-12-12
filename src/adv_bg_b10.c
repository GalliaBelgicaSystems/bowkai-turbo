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
#include "game.h"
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
    /* Stage 1: Bamboo Gauntlet (Outdoor Spring Day: Mt. Fuji, mountains, parallax clouds, sakura, shrine, lanterns, fences) */
    { BG_F_FUJI | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_MTNS,
      PROP_TREE, PROP_LANTERN, PROP_SHRINE, PROP_FENCE, 0, 2, 22 },
    /* Stage 2: Oni Citadel (Twilight: mountains, parallax clouds, wisps, pagoda, shrine, village, lanterns) */
    { BG_F_MTNS | BG_F_CLOUDS | BG_F_PCLOUDS | BG_F_PWISPS,
      PROP_PAGODA, PROP_SHRINE, PROP_VILLAGE, PROP_LANTERN, 0, 2, 21 },
    /* Stage 3: Mist Temple (Misty Spring: Mt. Fuji, mountains, parallax clouds, shrine, sakura, lanterns) */
    { BG_F_FUJI | BG_F_MTNS | BG_F_CLOUDS | BG_F_PCLOUDS,
      PROP_SHRINE, PROP_TREE, PROP_LANTERN, PROP_VILLAGE, 0, 2, 22 },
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
static void bg_stamp_pagoda(unsigned char r0, unsigned char c0, unsigned char bot_pal) {
    bg_t = 0xAF;
    BG_PUT(r0, (unsigned char)(c0 + 1), bg_t++, 0);
    BG_PUT(r0, (unsigned char)(c0 + 2), bg_t++, 0);
    for (bg_dr = 1; bg_dr < 5; bg_dr++) {
        bg_pr = (unsigned char)(r0 + bg_dr);
        bg_pp4 = (bg_dr == 4) ? (unsigned char)(bot_pal << 2) : 0;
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

/* Scan down column c on a flat stage to find the primary top walkable floor row (0 if none) */
static unsigned char bg_find_flat_floor(unsigned char c) {
    unsigned char r, prev_t, cur_t;
    ((unsigned char *)&bg_p2)[0] = c;
    ((unsigned char *)&bg_p2)[1] = 0x67;
    prev_t = *bg_p2;
    ((unsigned char *)&bg_p2)[1] = 0x68;
    for (r = 8; r < bg_rmax; r++) {
        cur_t = *bg_p2;
        if (prev_t == TILE_EMPTY && BG_IS_SOLID(cur_t)) return r;
        prev_t = cur_t;
        ((unsigned char *)&bg_p2)[1]++;
    }
    return 0;
}

static unsigned char bg_try_prop(unsigned char prop, unsigned char floor_r, unsigned char c,
                                 const BgRecipe *rec) {
    unsigned char share_floor = (unsigned char)((floor_r + ARENA_ROW_OFF) & 1);
    if (c & 1) c++;
    if (prop == PROP_PAGODA) {
        if (floor_r >= 8 && bg_solid_count(floor_r, c, 4) == 4 &&
            bg_rect_clear((unsigned char)(floor_r - 6), c, 4, 6)) {
            bg_stamp_pagoda((unsigned char)(floor_r - 5), c, share_floor ? 1 : 0);
            return 6;
        }
    } else if (prop == PROP_SHRINE) {
        if (floor_r >= 6 && bg_solid_count(floor_r, c, 6) == 6 &&
            bg_rect_clear((unsigned char)(floor_r - 4), c, 6, 4)) {
            bg_t = 0xC1;
            for (bg_dr = 0; bg_dr < 3; bg_dr++) {
                bg_pr = (unsigned char)(floor_r - 3 + bg_dr);
                bg_pp4 = (bg_dr == 2 && share_floor) ? 4 : 0;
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
            bg_stamp_rect((unsigned char)(floor_r - 2), c, 2, 2, 0xFB, 1);
            return 4;
        }
    } else if (prop == PROP_LANTERN) {
        if (floor_r >= 5 && bg_solid_count(floor_r, c, 1) == 1 &&
            bg_rect_clear((unsigned char)(floor_r - 3), c, 1, 3)) {
            /* Stone lantern looks crisp in Pal 1 (grey cobble/stone) or Pal 3 */
            bg_pp4 = share_floor ? 4 : 12;
            bg_pr = (unsigned char)(floor_r - 2); bg_pc = c; bg_pt = 0x7B; bg_put_fast();
            bg_pr = (unsigned char)(floor_r - 1); bg_pc = c; bg_pt = 0x7C; bg_put_fast();
            return 3;
        }
    } else if (prop == PROP_FENCE) {
        if (floor_r >= 4 && bg_solid_count(floor_r, c, 4) == 4 &&
            bg_rect_clear((unsigned char)(floor_r - 2), c, 4, 2)) {
            bg_pp4 = share_floor ? 4 : 12;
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

void adv_paint_backdrop_b10(unsigned char stage) {
    const BgRecipe *rec;
    unsigned char r, c, x_lim, p_idx, step, run_len, want_p, f_r, prev_t, cur_t;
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

    /* === PASS 1: Grounded Midground Props (planted on real flat floor segments) === */
    p_idx = (unsigned char)((stage + adv.zone) & 3);
    if (!bg_tall) {
        c = 6;
        while (c < (unsigned char)(x_lim - 6)) {
            if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
            f_r = 0;
            ((unsigned char *)&bg_p2)[0] = c;
            ((unsigned char *)&bg_p2)[1] = 0x67; /* row 7 */
            prev_t = *bg_p2;
            ((unsigned char *)&bg_p2)[1] = 0x68; /* row 8 */
            for (r = 8; r < bg_rmax; r++) {
                cur_t = *bg_p2;
                if (prev_t == TILE_EMPTY && BG_IS_SOLID(cur_t)) {
                    f_r = r;
                    break;
                }
                prev_t = cur_t;
                ((unsigned char *)&bg_p2)[1]++;
            }
            if (f_r >= 8) {
                run_len = 0;
                while (run_len < 8 && (unsigned char)(c + run_len) < x_lim &&
                       BG_IS_SOLID(bg_p2[run_len])) {
                    run_len++;
                }
                if (run_len >= 4) {
                    want_p = props[p_idx & 3];
                    step = bg_try_prop(want_p, f_r, c, rec);
                    if (!step && want_p != PROP_LANTERN) {
                        step = bg_try_prop(PROP_BONSAI, f_r, c, rec);
                    }
                    if (!step) {
                        step = bg_try_prop(PROP_LANTERN, f_r, c, rec);
                    }
                    if (step) {
                        p_idx++;
                        if (c >= (unsigned char)(x_lim - step - 15)) break;
                        c = (unsigned char)(c + step + 9);
                        continue;
                    }
                }
            }
            c = (unsigned char)(c + 2);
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
                        step = bg_try_prop(props[p_idx & 3], r, c, rec);
                        if (!step) step = bg_try_prop(PROP_LANTERN, r, c, rec);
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
            /* Ground-anchored 6x2 distant mountain strips along the pre-boss path only */
            bg_pp4 = 8;
            bg_t = 1;
            for (c = 2; c + 6 < x_lim; c = (unsigned char)(c + 6)) {
                if (bgm_pumping && nmi_last != nmi_cnt) audio_pump_fixed();
                f_r = bg_find_flat_floor((unsigned char)(c + 3));
                if (f_r >= 12 && ((f_r + ARENA_ROW_OFF) & 1) == 0 &&
                    bg_solid_count(f_r, c, 6) == 6 &&
                    bg_rect_clear((unsigned char)(f_r - 2), c, 6, 2)) {
                    r = (unsigned char)(f_r - 2);
                    bg_put2x2_flat(r, c, 0xE1, 0xE7);
                    bg_put2x2_flat(r, (unsigned char)(c + 2), 0xE3, 0xE9);
                    bg_put2x2_flat(r, (unsigned char)(c + 4), 0xE5, 0xEB);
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

/* === Smooth Multi-Layer OAM_BEHIND Parallax Sky Clouds (PRG10) ===
   100% static when the player/camera is stationary; glides smoothly at 0.25x (far)
   and 0.50x (mid) horizontal parallax + 0.125x vertical parallax on tall stages.
   Drawn LAST in OAM (lowest sprite priority) with OAM_BEHIND (0x20), so clouds pass
   naturally behind all walls, platforms, trees, pagodas, and Mt. Fuji, and never
   steal priority from gameplay sprites. Four strictly disjoint Y bands ensure <= 4
   cloud sprites on any scanline. */
static const unsigned char stage_cloud_attr[ADV_STAGE_COUNT] = {
    0x21, /* Stage 1: Bamboo Gauntlet (cobalt/white) */
    0x21, /* Stage 2: Oni Citadel (night blue/white) */
    0x21, /* Stage 3: Mist Temple (cobalt/white) */
    0x20, /* Stage 4: Demon Spire (crimson/ash) */
    0x21, /* Stage 5: Frost Temple (arctic blue/white) */
    0x23, /* Stage 6: Sky Shrine (gold/white) */
    0x21, /* Stage 7: Tiger Lair Z0 (storm clouds) */
    0x20, /* Stage 8: Crimson Keep Z0 (volcanic ash) */
    0x21, /* Stage 9: Iron Pagoda (twilight clouds) */
    0x20, /* Stage 10: Ember Dunes (volcanic ash) */
    0x21, /* Stage 11: Winter Palace (arctic clouds) */
    0x23  /* Stage 12: Sky Ascent (gold/white) */
};

static unsigned int cl_bx;
static unsigned int cl_tx;
static unsigned char cl_cy;
static unsigned char cl_a;
static unsigned char cl_ah;
static unsigned char cl_yoff;
static unsigned int cl_far;
static unsigned int cl_mid;
static unsigned int cl_so;

#define CLOUD_PUT_EDGE(ox, tile, fl) do { \
    cl_tx = cl_bx + (ox); \
    if (cl_tx >= 24 && cl_tx < 280) { \
        zp_sx = (unsigned char)((unsigned char)cl_tx - 24); \
        zp_sy = cl_cy; \
        zp_st = (tile); \
        zp_sa = (fl); \
        fast_spr(); \
    } \
} while (0)

static void draw_cloud_4x2_b10(unsigned char y) {
    if (cl_bx >= 280 || spr_idx >= 232) return;
    if (cl_bx >= 24 && cl_bx < 224) {
        unsigned char sx = (unsigned char)((unsigned char)cl_bx - 24);
        zp_sy = y;
        zp_st = SPR_CLOUD_TOP;
        zp_sa = cl_a;  zp_sx = (unsigned char)(sx + 8);  fast_spr();
        zp_sa = cl_ah; zp_sx = (unsigned char)(sx + 16); fast_spr();
        zp_sy = (unsigned char)(y + 8);
        zp_sa = cl_a;
        zp_st = SPR_CLOUD_EDGE; zp_sx = sx;                       fast_spr();
        zp_st = SPR_CLOUD_MID;  zp_sx = (unsigned char)(sx + 8);  fast_spr();
        zp_sa = cl_ah;
        zp_sx = (unsigned char)(sx + 16);                         fast_spr();
        zp_st = SPR_CLOUD_EDGE; zp_sx = (unsigned char)(sx + 24); fast_spr();
    } else {
        cl_cy = y;
        CLOUD_PUT_EDGE(8,  SPR_CLOUD_TOP,  cl_a);
        CLOUD_PUT_EDGE(16, SPR_CLOUD_TOP,  cl_ah);
        cl_cy = (unsigned char)(y + 8);
        CLOUD_PUT_EDGE(0,  SPR_CLOUD_EDGE, cl_a);
        CLOUD_PUT_EDGE(8,  SPR_CLOUD_MID,  cl_a);
        CLOUD_PUT_EDGE(16, SPR_CLOUD_MID,  cl_ah);
        CLOUD_PUT_EDGE(24, SPR_CLOUD_EDGE, cl_ah);
    }
}

static void draw_cloud_3x2_b10(unsigned char y) {
    if (cl_bx >= 280 || spr_idx >= 240) return;
    if (cl_bx >= 24 && cl_bx < 232) {
        unsigned char sx = (unsigned char)((unsigned char)cl_bx - 24);
        zp_sy = y;
        zp_st = SPR_CLOUD_TOP;  zp_sa = cl_a;  zp_sx = (unsigned char)(sx + 8);  fast_spr();
        zp_sy = (unsigned char)(y + 8);
        zp_st = SPR_CLOUD_EDGE; zp_sx = sx;                       fast_spr();
        zp_st = SPR_CLOUD_MID;  zp_sx = (unsigned char)(sx + 8);  fast_spr();
        zp_st = SPR_CLOUD_EDGE; zp_sa = cl_ah; zp_sx = (unsigned char)(sx + 16); fast_spr();
    } else {
        cl_cy = y;
        CLOUD_PUT_EDGE(8,  SPR_CLOUD_TOP,  cl_a);
        cl_cy = (unsigned char)(y + 8);
        CLOUD_PUT_EDGE(0,  SPR_CLOUD_EDGE, cl_a);
        CLOUD_PUT_EDGE(8,  SPR_CLOUD_MID,  cl_a);
        CLOUD_PUT_EDGE(16, SPR_CLOUD_EDGE, cl_ah);
    }
}

static void draw_cloud_2x1_b10(unsigned char y) {
    if (cl_bx >= 280 || spr_idx >= 248) return;
    if (cl_bx >= 24 && cl_bx < 240) {
        unsigned char sx = (unsigned char)((unsigned char)cl_bx - 24);
        zp_sy = y;
        zp_st = SPR_CLOUD_EDGE;
        zp_sa = cl_a;  zp_sx = sx;                      fast_spr();
        zp_sa = cl_ah; zp_sx = (unsigned char)(sx + 8); fast_spr();
    } else {
        cl_cy = y;
        CLOUD_PUT_EDGE(0,  SPR_CLOUD_EDGE, cl_a);
        CLOUD_PUT_EDGE(8,  SPR_CLOUD_EDGE, cl_ah);
    }
}

void adv_clouds_oam_b10(void) {
    unsigned char stg = adv.stage;

    if (stg >= ADV_STAGE_COUNT) return;
    /* Skip full-BG boss arenas (Stage 7 Gashadokuro, Stage 8 Yamata-no-Orochi) */
    if ((stg == 6 || stg == 7) && !adv.has_portal) return;

    cl_a = stage_cloud_attr[stg];
    cl_ah = (unsigned char)(cl_a | OAM_FLIP_H);
    cl_far = adv.cam_x >> 2;  /* 0.25x distant cumulus layer */
    cl_mid = adv.cam_x >> 1;  /* 0.50x mid wispy cloud layer */
    cl_so = (unsigned int)((stg & 7) << 4);

    if (adv.rows > 26) {
        unsigned char cs = (unsigned char)(adv.cam_y >> 3);
        cl_yoff = (cs < 48) ? (unsigned char)(48 - cs) : 0;
    } else {
        cl_yoff = 0;
    }

    /* Cloud 0: Large 4x2 cumulus (Far 0.25x, y = 32..47 + yoff, twin-wrapped mod 512) */
    cl_bx = (56 + cl_so - cl_far) & 511;
    if (cl_bx < 280) draw_cloud_4x2_b10((unsigned char)(32 + cl_yoff));
    cl_bx ^= 256;
    if (cl_bx < 280) draw_cloud_4x2_b10((unsigned char)(32 + cl_yoff));

    /* Cloud 1: Small 2x1 wisp (Mid 0.50x, y = 52..59 + yoff) */
    cl_bx = (188 + cl_so - cl_mid) & 511;
    if (cl_bx < 280) draw_cloud_2x1_b10((unsigned char)(52 + cl_yoff));
    cl_bx ^= 256;
    if (cl_bx < 280) draw_cloud_2x1_b10((unsigned char)(52 + cl_yoff));

    /* Cloud 2: Medium 3x2 cumulus (Far 0.25x, y = 64..79 + yoff) */
    cl_bx = (216 + cl_so - cl_far) & 511;
    if (cl_bx < 280) draw_cloud_3x2_b10((unsigned char)(64 + cl_yoff));
    cl_bx ^= 256;
    if (cl_bx < 280) draw_cloud_3x2_b10((unsigned char)(64 + cl_yoff));

    /* Cloud 3: Small 2x1 wisp (Mid 0.50x, y = 84..91 + yoff) */
    cl_bx = (92 + cl_so - cl_mid) & 511;
    if (cl_bx < 280) draw_cloud_2x1_b10((unsigned char)(84 + cl_yoff));
    cl_bx ^= 256;
    if (cl_bx < 280) draw_cloud_2x1_b10((unsigned char)(84 + cl_yoff));
}
