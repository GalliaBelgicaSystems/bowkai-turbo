#include "game.h"
#include "adv_col_lut.h"

/* Bank 2: Adventure Mode Stage Loader, RLE Unpacker, Attr Precompute & Initial VRAM Draw */

typedef struct {
    unsigned char type;
    unsigned int  x;
    unsigned int  y;
    signed char   vx;
    unsigned int  minx;
    unsigned int  maxx;
    unsigned char tmr;
} AdvEnDef;

typedef struct {
    unsigned char type;
    unsigned int  x;
    unsigned int  y;
} AdvPupDef;

unsigned char adv_cp_active;
unsigned char adv_cp_stage;
unsigned int  adv_cp_x;
unsigned int  adv_cp_y;

#include "adventure_levels.h"

/* Stage RLE lives in BANK4 (src/adv_rle.c); decoded via fixed-bank
   adv_decode_rle_fixed() which maps BANK4, unpacks into arena_map/attrs,
   then restores BANK2. No direct RLE pointers here. */

static const AdvEnDef adv_en_tbl[2][MAX_ADV_ENEMIES] = {
    {
        { EN_SLIME,  88,  192,  1, 64,  118, 0 },
        { EN_BAT,    200, 148,  1, 168, 248, 0 },
        { EN_SLIME,  368, 192, -1, 352, 392, 0 },
        { EN_ARCHER, 440, 88,   0, 0,   0,  45 },
        { EN_BAT,    496, 120,  1, 464, 560, 0 },
        { EN_SLIME,  532, 208,  1, 528, 560, 0 },
        { EN_ARCHER, 656, 136,  0, 0,   0,  60 },
        { EN_BAT,    710, 112, -1, 664, 752, 0 },
        { 0, 0, 240, 0, 0, 0, 0 },
        { 0, 0, 240, 0, 0, 0, 0 }
    },
    {
        { EN_SLIME,  104, 208,  1, 84,  134, 0 },
        { EN_ARCHER, 152, 120,  0, 0,   0,  40 },
        { EN_BAT,    248, 144,  1, 208, 296, 0 },
        { EN_SLIME,  384, 208, -1, 364, 414, 0 },
        { EN_BAT,    440, 112,  1, 368, 496, 0 },
        { EN_SLIME,  600, 184,  1, 584, 624, 0 },
        { EN_ARCHER, 584, 120,  0, 0,   0,  55 },
        { EN_SLIME,  768, 200,  1, 752, 816, 0 },
        { EN_BAT,    816, 112, -1, 748, 872, 0 },
        { 0, 0, 240, 0, 0, 0, 0 }
    }
};

static const AdvEnDef adv_haz_tbl[2][MAX_ADV_HAZARDS] = {
    {
        { 1, 224, 188,  1, 196, 264, 0 },
        { 1, 576, 160,  1, 552, 640, 0 },
        { 1, 700, 180, -1, 660, 744, 0 },
        { 0, 0, 240, 0, 0, 0, 0 }
    },
    {
        { 1, 192, 176,  1, 160, 248, 0 },
        { 1, 480, 184, -1, 448, 528, 0 },
        { 1, 768, 184,  1, 736, 840, 0 },
        { 0, 0, 240, 0, 0, 0, 0 }
    }
};

static const AdvPupDef adv_pup_tbl[2][MAX_ADV_PUPS] = {
    {
        { PUP_SHIELD, 172, 64  },
        { PUP_BOMB,   392, 88  },
        { PUP_HEART,  460, 112 },
        { PUP_WINGS,  608, 128 },
        { PUP_HEART,  740, 64  },
        { PUP_NONE,   0,   240 }
    },
    {
        { PUP_SHIELD, 156, 56  },
        { PUP_DRILL,  332, 192 },
        { PUP_HEART,  408, 88  },
        { PUP_BOLT,   592, 104 },
        { PUP_HEART,  708, 88  },
        { PUP_HEART,  860, 88  }
    }
};

/* One uniform pointer table per entity kind, so the loader has no stage-index
   chains: 0-1 hand-authored, 2-10 generated (8-10 are the tall mixed snakes),
   11 the tall proof ascent. */
static const AdvEnDef * const adv_stage_en[ADV_STAGE_COUNT] = {
    adv_en_tbl[0], adv_en_tbl[1],
    adv_gen_en_tbl[0], adv_gen_en_tbl[1], adv_gen_en_tbl[2],
    adv_gen_en_tbl[3], adv_gen_en_tbl[4], adv_gen_en_tbl[5],
    adv_gen_en_tbl[6], adv_gen_en_tbl[7], adv_gen_en_tbl[8],
    adv_proof_en_tbl
};
static const AdvEnDef * const adv_stage_haz[ADV_STAGE_COUNT] = {
    adv_haz_tbl[0], adv_haz_tbl[1],
    adv_gen_haz_tbl[0], adv_gen_haz_tbl[1], adv_gen_haz_tbl[2],
    adv_gen_haz_tbl[3], adv_gen_haz_tbl[4], adv_gen_haz_tbl[5],
    adv_gen_haz_tbl[6], adv_gen_haz_tbl[7], adv_gen_haz_tbl[8],
    adv_proof_haz_tbl
};
static const AdvPupDef * const adv_stage_pup[ADV_STAGE_COUNT] = {
    adv_pup_tbl[0], adv_pup_tbl[1],
    adv_gen_pup_tbl[0], adv_gen_pup_tbl[1], adv_gen_pup_tbl[2],
    adv_gen_pup_tbl[3], adv_gen_pup_tbl[4], adv_gen_pup_tbl[5],
    adv_gen_pup_tbl[6], adv_gen_pup_tbl[7], adv_gen_pup_tbl[8],
    adv_proof_pup_tbl
};

/* Boss init: type, HP, x offset from boss_cam_x, y, vx, vy, opening timer,
   grounded, y-from-floor. Tall stages (mixed snakes 8-10, proof ascent 11)
   hang their bosses over the scanned arena floor instead of a fixed y, so
   grounded rematches drop onto the arena floor wherever it scanned. */
typedef struct {
    unsigned char type;
    unsigned char hp;
    unsigned char xo;
    unsigned char y;
    signed char   vx;
    signed char   vy;
    unsigned char tmr;
    /* flags: bit 0 = grounded brawler, bit 1 = y derives from the arena floor */
    unsigned char flags;
} AdvBossDef;
#define BOSS_F_GND    0x01
#define BOSS_F_YFLOOR 0x02

static const AdvBossDef adv_boss_tbl[ADV_STAGE_COUNT] = {
    /* Daitengu: airborne opener */
    { BOSS_TENGU,    6,  168, 84,  -1, 1, 50, 0 },
    { BOSS_SHOGUN,   8,  176, 168, -1, 0, 45, BOSS_F_GND },
    { BOSS_OROCHI,   8,  176, 168, -1, 0, 42, BOSS_F_GND },
    { BOSS_TAMAMO,   10, 176, 168, -2, 0, 35, BOSS_F_GND },
    /* Nobunaga: Shuten-Doji art, Shogun-brawler stats */
    { BOSS_NOBUNAGA, 10, 176, 168, -2, 0, 38, BOSS_F_GND },
    /* Kenshin: Daitengu art, Tengu-flyer stats */
    { BOSS_KENSHIN,  8,  168, 84,  -2, 1, 44, 0 },
    /* Shingen: Orochi art, Orochi-hunter stats */
    { BOSS_SHINGEN,  10, 176, 168, -2, 0, 36, BOSS_F_GND },
    /* Yukimura: Tamamo art, Tamamo-duelist stats */
    { BOSS_YUKIMURA, 12, 176, 168, -2, 0, 30, BOSS_F_GND },
    /* Shingen rematch: full 12 HP with a faster opener (tall arena floor) */
    { BOSS_SHINGEN,  12, 176, 168, -2, 0, 32, BOSS_F_GND | BOSS_F_YFLOOR },
    /* Nobunaga rematch: full 12 HP with a faster opener (tall arena floor) */
    { BOSS_NOBUNAGA, 12, 176, 168, -2, 0, 30, BOSS_F_GND | BOSS_F_YFLOOR },
    /* Yukimura rematch: the fastest opener of the campaign (tall arena floor) */
    { BOSS_YUKIMURA, 12, 176, 168, -2, 0, 24, BOSS_F_GND | BOSS_F_YFLOOR },
    /* Proof ascent: Kenshin art over the scanned summit floor */
    { BOSS_KENSHIN,  8,  120, 0,   -2, 1, 44, BOSS_F_YFLOOR }
};

/* Tile mapping lives in the BANK4 unpacker (src/adv_unpack.c: u_char_to_tile /
   u_tile_pal / u_biome_*); the banked RLE decode is the single converter so
   the two copies cannot drift. Only the row-29 VRAM helper stays here. */
/* Tile solidity uses the shared collision LUT (classes 4/5 are solid). */
static unsigned char adv_tile_solid_b2(unsigned char t) {
    if ((t & 0xF0) != 0x10) return 0;
    return adv_col_lut_class[t & 0x0F] >= COL_SOLID;
}

/* Snap the camera to the player (used at spawn and pit respawn). Tall stages
   keep cam_y on the tile grid inside [ARENA_Y_TOP, rows*8-216] so the 30-row
   nametable cycle stays exact. */
static void adv_snap_cam_b2(void) {
    unsigned int max_cx = (unsigned int)adv.cols * 8 - 256;
    signed int max_cy = ((signed int)adv.rows * 8 - 216) & ~7;
    adv.cam_x = (adv.px > 104) ? (adv.px - 104) : 0;
    if (adv.cam_x > max_cx) adv.cam_x = max_cx;
    adv.cam_y = (adv.py > 120) ? (adv.py - 120) : 0;
    if (adv.rows > 26) {
        if ((signed int)adv.cam_y > max_cy) adv.cam_y = (unsigned int)max_cy;
        if ((signed int)adv.cam_y < ARENA_Y_TOP) adv.cam_y = ARENA_Y_TOP;
    } else {
        adv.cam_y = 0;
    }
    adv.cam_y &= ~7;
    p_px[0] = (adv.px >= adv.cam_x) ? (unsigned char)(adv.px - adv.cam_x) : 255;
    p_py[0] = (adv.py >= adv.cam_y) ? (unsigned char)(adv.py - adv.cam_y) : 255;
}

static unsigned char adv_tile_at_sr(unsigned char sr, unsigned char c) {
    if (sr < ARENA_ROW_OFF) return TILE_EMPTY;
    if (sr == 29) {
        return arena_map[(25U << 8) + c];
    }
    return arena_map[((unsigned int)(sr - ARENA_ROW_OFF) << 8) + c];
}

void adv_load_stage_b2(unsigned char stage) {
    unsigned char c, ncols, nrows, sh;
    unsigned char *p;
    unsigned int off = 0, aidx;
    const AdvEnDef *ets;
    const AdvPupDef *pus;
    const AdvBossDef *bs;

    p = (unsigned char *)0x7C00;
    for (off = 0; off < sizeof(AdvState); off++) p[off] = 0;
    for (off = 0; off < 512; off++) adv_attrs[off] = 0;

    if (stage >= ADV_STAGE_COUNT) stage = 0;
    adv.stage = stage;
    adv.hp = ADV_MAX_HP;
    ncols = adv_stage_cols[stage];
    nrows = adv_stage_rows[stage];
    adv.cols = ncols;
    adv.rows = nrows;
    adv.boss_col = adv_stage_boss_col[stage];
    {
        unsigned int max_cx = (unsigned int)ncols * 8 - 256;
        unsigned int want_cx = ((unsigned int)adv.boss_col) << 3;
        adv.boss_cam_x = (want_cx > max_cx) ? max_cx : want_cx;
    }
    adv.chk_x = adv_stage_chk_x[stage];
    adv.chk_y = adv_stage_chk_y[stage];

    /* Banked decode: fixed-bank helper maps BANK4 (RLE), unpacks, restores BANK2. */
    adv_decode_rle_fixed(stage, ncols, nrows);

    /* Bottom row 29 border sits in top quadrant of attr row 7 matching row 25 solid floor (Pal 1).
       Flat-only: tall rows map to VRAM directly, so the unpacker attrs are complete. */
    if (nrows <= 26) {
        off = 25U << 8;
        for (c = 0; c < ncols; c++) {
            if (arena_map[off + c] != TILE_EMPTY) {
                sh = (unsigned char)(c & 2);
                aidx = (7U << 6) | (c >> 2);
                adv_attrs[aidx] = (unsigned char)((adv_attrs[aidx] & ~(3 << sh)) | (1 << sh));
            }
        }
    }
    /* Arena floor: solid-top in column boss_col+4 (drives the lock band, the
       Tengu altitude band and boss-arrow drops). Flat stages scan up from the
       bottom (the arena sits on the ground line); tall stages scan down from
       the top, because the arena is the summit the player climbed to. */
    {
        unsigned char bc = (adv.boss_col + 4 < ncols) ? (unsigned char)(adv.boss_col + 4) : (unsigned char)(ncols - 1);
        signed char r;
        adv.boss_floor_y = (unsigned int)nrows * 8 + 16;
        if (nrows > 26) {
            /* Tall: skip the HUD/backdrop rows 0-2 (row 0 carries the "|"
               pillar trim, which is solid and would stop the scan at the
               top). The arena is the summit/depths floor far below. */
            for (r = 3; r < (signed char)nrows; r++) {
                unsigned char rr = (unsigned char)r;
                unsigned char t = arena_map[((unsigned int)rr << 6) + bc];
                if (adv_tile_solid_b2(t)) {
                    adv.boss_floor_y = (unsigned int)ARENA_Y_TOP + ((unsigned int)rr << 3);
                    break;
                }
            }
        } else {
            for (r = (signed char)(nrows - 1); r >= 0; r--) {
                unsigned char rr = (unsigned char)r;
                unsigned char t = arena_map[((unsigned int)rr << 8) + bc];
                if (adv_tile_solid_b2(t)) {
                    unsigned char above = (r == 0) ? TILE_EMPTY : arena_map[((unsigned int)(unsigned char)(r - 1) << 8) + bc];
                    if (!adv_tile_solid_b2(above)) {
                        adv.boss_floor_y = (unsigned int)ARENA_Y_TOP + ((unsigned int)rr << 3);
                        break;
                    }
                }
            }
        }
    }
    adv.boss_cam_y = (adv.boss_floor_y > 240) ? adv.boss_floor_y - 240 : 0;
    if (nrows > 26) {
        /* Tall: keep the locked camera inside [ARENA_Y_TOP, max_camy] (and
           tile-aligned) so the 30-row nametable cycle stays exact; the flat
           formula above can yield 0, which would show shaft rows at the top
           of the boss screen. */
        signed int m = ((signed int)nrows * 8 - 216) & ~7;
        signed int want = (signed int)adv.boss_floor_y - 240;
        if (want < (signed int)ARENA_Y_TOP) want = ARENA_Y_TOP;
        if (want > m) want = m;
        adv.boss_cam_y = (unsigned int)(want & ~7);
    }
    /* Preserve HUD top-row Palette 3 (low nibble = $F) across all 256-stride
       streamed columns. Flat-only: tall stages use adv_attrs as the full
       2x8x8 attribute table, so forcing the low nibble here would paint
       NT-A's whole table palette 3. */
    if (nrows <= 26) {
        for (c = 0; c < 64; c++) {
            adv_attrs[c] = (unsigned char)((adv_attrs[c] & 0xF0) | 0x0F);
        }
    }

    if (adv_cp_active && adv_cp_stage == stage) {
        adv.px = adv_cp_x;
        adv.py = adv_cp_y;
        adv.safe_x = adv_cp_x;
        adv.safe_y = adv_cp_y;
        adv_snap_cam_b2();
        if (nrows <= 26 && adv.cam_x >= adv.boss_cam_x) adv.cam_x = adv.boss_cam_x - 8;
        p_px[0] = (unsigned char)(adv.px - adv.cam_x);
        p_py[0] = (unsigned char)(adv.py - adv.cam_y);
        adv.chk_hit = 1;
    } else {
        /* Every flat stage spawns at (24,186); only the proof ascent differs.
           Mixed tall stages spawn on their intro floor (row nrows-26), which
           scales with the stage height. Computed, not tabled: BANK2 rodata
           is full, and the formula reproduces 186 exactly at 48 rows. */
        adv.px = 24;
        adv.py = (stage == ADV_CAMPAIGN_COUNT) ? 394
            : (nrows > 26 ? (unsigned int)(24 + ((unsigned int)(nrows - 26) << 3) - 14) : 186);
        adv.safe_x = adv.px;
        adv.safe_y = adv.py;
        adv_snap_cam_b2();
    }
    p_active[0] = SLOT_HUMAN;
    p_alive[0] = 1;
    p_subx[0] = 0; p_suby[0] = 0;
    p_vx[0] = 0; p_vy[0] = 0;
    p_facing[0] = 0; p_aim[0] = DIR_E;
    p_ground[0] = 1; p_wall[0] = 0;
    p_coyote[0] = 0; p_jbuf[0] = 0; p_drop[0] = 0;
    p_draw[0] = 0; p_catch[0] = 0;
    p_ammo[0] = MAX_AMMO;
    p_anim[0] = 0; p_invuln[0] = 30;
    p_shield[0] = 0; p_wings[0] = 0; p_airjump[0] = 1;
    p_arrtype[0] = ARR_NORMAL; p_spec_cnt[0] = 0;
    p_dash[0] = 0; p_dash_cd[0] = 0;
    p_tap_dir[0] = 0; p_tap_tmr[0] = 0;
    p_duck[0] = 0; p_cloak[0] = 0; p_portal_cd[0] = 0;

    for (c = 1; c < MAX_PLAYERS; c++) { p_active[c] = SLOT_OFF; p_alive[c] = 0; }
    for (c = 0; c < MAX_ARROWS; c++) { a_state[c] = ARROW_FREE; a_kind[c] = ARR_NORMAL; a_bounce[c] = 0; }
    for (c = 0; c < MAX_BRAMBLES; c++) br_tmr[c] = 0;
    br_active_cnt = 0;
    for (c = 0; c < MAX_GHOSTS; c++) gh_active[c] = 0;
    for (c = 0; c < MAX_TARGETS; c++) tr_alive[c] = 0;
    for (c = 0; c < MAX_PARTICLES; c++) pt_tmr[c] = 0;
    for (c = 0; c < MAX_HAZARDS; c++) h_active[c] = 0;

    ets = adv_stage_en[stage];
    for (c = 0; c < MAX_ADV_ENEMIES; c++) {
        const AdvEnDef *e = &ets[c];
        if (adv.chk_hit && e->type != EN_NONE && (e->x + 16 < adv_cp_x)) continue;
        adv.en_type[c] = e->type;
        adv.en_x[c]    = e->x;
        adv.en_y[c]    = e->y;
        adv.en_vx[c]   = e->vx;
        adv.en_vy[c]   = (e->type == EN_BAT && e->vx == 0 && e->tmr) ? -1 : 1;
        adv.en_hp[c]   = 1;
        adv.en_minx[c] = e->minx;
        adv.en_maxx[c] = e->maxx;
        adv.en_tmr[c]  = e->tmr;
    }
    ets = adv_stage_haz[stage];
    for (c = 0; c < MAX_ADV_HAZARDS; c++) {
        const AdvEnDef *hz = &ets[c];
        /* Firebar ROM packing (kind==HZ_FIREBAR): y=pivot y, vx=tick speed
           1/2/4, minx=center_x, maxx=start phase 0..31. The runtime
           (src/adv_actors_b5.c) advances fb_tick and derives the phase;
           firebar.c holds only the baked 24px arm table. ah_active is the
           hazard type, so every bar renders and collides as one tip ball. */
        adv.ah_active[c] = hz->type;
        /* Firebar tick starts at 0; phase derives from tick + ROM start phase. */
        adv.ah_x[c]      = (hz->type == HZ_FIREBAR) ? 0 : hz->x;
        fb_tick[c]       = 0;
        adv.ah_y[c]      = hz->y;
        adv.ah_vx[c]     = hz->vx;
        adv.ah_minx[c]   = hz->minx;
        adv.ah_maxx[c]   = hz->maxx;
    }
    pus = adv_stage_pup[stage];
    for (c = 0; c < MAX_ADV_PUPS; c++) {
        const AdvPupDef *pu = &pus[c];
        adv.ap_type[c] = pu->type;
        adv.ap_x[c]    = pu->x;
        adv.ap_y[c]    = pu->y;
    }

    bs = &adv_boss_tbl[stage];
    adv.boss_type = bs->type;
    adv.boss_hp = bs->hp;
    adv.boss_max_hp = bs->hp;
    adv.boss_x = adv.boss_cam_x + bs->xo;
    adv.boss_y = (bs->flags & BOSS_F_YFLOOR) ? ((adv.boss_floor_y > 96) ? (unsigned int)(adv.boss_floor_y - 96) : 48)
                                                 : (unsigned int)bs->y;
    adv.boss_vx = bs->vx;
    adv.boss_vy = bs->vy;
    adv.boss_tmr = bs->tmr;
    adv.boss_gnd = (unsigned char)(bs->flags & BOSS_F_GND);
}

static void adv_write_vram_cols(unsigned char c_start, unsigned char count) {
    unsigned char i, r, nt, nc;
    unsigned int base;
    unsigned char col_buf[27];

    for (i = 0; i < count; i++) {
        unsigned char c = c_start + i;
        if (c >= adv.cols) break;
        nt = (c & 32) ? 1 : 0;
        nc = c & 31;
        base = nt ? NAMETABLE_B : NAMETABLE_A;
        for (r = 0; r < ARENA_ROWS; r++) {
            col_buf[r] = arena_map[((unsigned int)r << 8) + c];
        }
        col_buf[26] = adv_tile_at_sr(29, c);
        vram_inc(1);
        vram_adr(base + (3 << 5) + nc);
        vram_write(col_buf, 27);
        vram_inc(0);

        if ((c & 3) == 3 || i == count - 1) {
            unsigned char acol = nc >> 2;
            unsigned char gcol = c >> 2;
            unsigned int aadr = (nt ? 0x27C0 : 0x23C0) + acol;
            unsigned char ar;
            for (ar = 0; ar < 8; ar++) {
                vram_adr(aadr + ((unsigned int)ar << 3));
                vram_put(adv_attrs[((unsigned int)ar << 6) + gcol]);
            }
        }
    }
}

/* Tall init: the nametable tile area is a 30-row cycle (rows 30-31 are the
   attribute table), so exactly one 30-row window starting at tall_win_row()
   is drawn; a 32-row fill would write tile bytes into NT rows 30-31 and
   stomp the attributes, and could overwrite the two visible top rows. */
static void adv_draw_init_tall_b2(void) {
    unsigned char c, w, R;
    unsigned char c0 = (unsigned char)(adv.cam_x >> 3);
    unsigned char r0 = (adv.cam_y >= ARENA_Y_TOP) ? (unsigned char)((adv.cam_y - ARENA_Y_TOP) >> 3) : 0;
    unsigned char ncols = 34;
    if ((unsigned int)r0 + 30 > adv.rows) {
        r0 = (adv.rows <= 30) ? 0 : (unsigned char)(adv.rows - 30);
    }
    vram_adr(NAMETABLE_A);
    vram_fill(TILE_EMPTY, 960);
    vram_adr(NAMETABLE_B);
    vram_fill(TILE_EMPTY, 960);
    vram_adr(0x23C0);
    vram_write(adv_attrs, 64);
    vram_adr(0x27C0);
    vram_write(adv_attrs + 64, 64);
    for (w = r0; (unsigned int)w < (unsigned int)r0 + 30; w++) {
        R = (unsigned char)(((unsigned int)w + ARENA_ROW_OFF) % 30);
        for (c = c0; (unsigned int)c < (unsigned int)c0 + ncols && c < adv.cols; c++) {
            unsigned int base = (c & 32) ? NAMETABLE_B : NAMETABLE_A;
            vram_adr(base + ((unsigned int)R << 5) + (c & 31));
            vram_put(arena_map[((unsigned int)w << 6) + c]);
        }
    }
    adv.last_cam_col = c0;
    adv.last_cam_row = r0;
}

void adv_draw_init_vram_b2(void) {
    unsigned char c0;
    if (adv.rows > 26) { adv_draw_init_tall_b2(); return; }
    c0 = (unsigned char)(adv.cam_x >> 3);
    vram_adr(NAMETABLE_B);
    vram_fill(TILE_EMPTY, 960);
    vram_adr(NTADR_B(0, 2));
    vram_fill(TILE_DIVIDER, 32);
    adv_write_vram_cols(c0, 34);
    adv.last_cam_col = c0;
}

void adv_restore_view_vram_b2(void) {
    unsigned char c0;
    if (adv.rows > 26) { adv_draw_init_tall_b2(); return; }
    c0 = (unsigned char)(adv.cam_x >> 3);
    adv_write_vram_cols(c0, 34);
}

