#include "game.h"
#include "adv_col_lut.h"

/* Bank 2: Adventure Mode Stage Loader, Attr Precompute & Initial VRAM Draw */

unsigned char adv_cp_active;
unsigned char adv_cp_stage;
unsigned char adv_cp_zone;
unsigned char adv_zone_cur;
unsigned int  adv_cp_x;
unsigned int  adv_cp_y;

#include "adventure_levels.h"
#include "gashadokuro_map.h"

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
    { BOSS_TENGU,      6,  168, 84,  -1, 1, 50, 0 },
    /* Tsuchigumo: dangling center spider spitting 3 flaring webs (Oni Citadel) */
    { BOSS_TSUCHIGUMO, 8,  112, 84,   0, 1, 44, 0 },
    /* Yuki-Onna: floating bullet-hell ice spirit (Mist Temple) */
    { BOSS_YUKIONNA,   8,  168, 84,  -1, 1, 48, 0 },
    { BOSS_TAMAMO,     10, 176, 168, -2, 0, 35, BOSS_F_GND | BOSS_F_YFLOOR },
    /* Oni: club-smash ground shockwave & jump-slam diagonal rocks (Ashen Market) */
    { BOSS_ONI,        10, 176, 168, -1, 0, 38, BOSS_F_GND },
    /* Kenshin: Daitengu art, Tengu-flyer stats (tall arena floor) */
    { BOSS_KENSHIN,    8,  168, 84,  -2, 1, 44, BOSS_F_YFLOOR },
    /* Gashadokuro: full-height Kraid-style giant skeleton throwing wall-sticking femurs */
    { BOSS_GASHADOKURO, 12, 160, 48,   0, 0, 18, 0 },
    /* Yamata-no-Orochi: full-screen 8-headed hydra in BG (player walks in front; heads attack one at a time) */
    { BOSS_OROCHI_FULL, 12,  22, 98,   0, 0, 44, 0 },
    /* Tsuchigumo rematch: Iron Pagoda 12 HP dangling spider (tall arena floor) */
    { BOSS_TSUCHIGUMO, 12, 112, 84,   0, 1, 32, BOSS_F_YFLOOR },
    /* Oni rematch: Ember Dunes 12 HP club-smash & jump-slam Oni (tall arena floor) */
    { BOSS_ONI,        12, 176, 168, -2, 0, 30, BOSS_F_GND | BOSS_F_YFLOOR },
    /* Yuki-Onna finale: Winter Palace full 12 HP bullet-hell ice spirit (tall arena floor) */
    { BOSS_YUKIONNA,   12, 168, 84,  -2, 1, 34, BOSS_F_YFLOOR },
    /* Proof ascent: Kenshin art over the scanned summit floor */
    { BOSS_KENSHIN,    8,  120, 0,   -2, 1, 44, BOSS_F_YFLOOR }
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
    const AdvBossDef *bs;

    p = (unsigned char *)0x7C00;
    for (off = 0; off < sizeof(AdvState); off++) p[off] = 0;
    for (off = 0; off < 512; off++) adv_attrs[off] = 0;

    (void)adv_stage_cols;
    (void)adv_has_zone0;
    if (stage >= ADV_STAGE_COUNT) stage = 0;
    adv.stage = stage;
    adv.zone = adv_boss_rush ? 1 : adv_zone_cur;
    adv.hp = ADV_MAX_HP;

    /* Banked decode: maps BANK4 (Zone 1) or BANK6 (Zone 0), fills adv.* metadata/entities & unpacks RLE. */
    adv_decode_rle_fixed(stage, adv.zone);
    ncols = adv.cols;
    nrows = adv.rows;
    if (!adv.has_portal) {
        unsigned int max_cx = (unsigned int)ncols * 8 - 256;
        unsigned int want_cx = ((unsigned int)adv.boss_col) << 3;
        adv.boss_cam_x = (want_cx > max_cx) ? max_cx : want_cx;
    }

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
                unsigned char t = arena_map[((unsigned int)rr << ((ncols > 64) ? 7 : 6)) + bc];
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

    if (adv_boss_rush && !adv.has_portal) {
        adv.cam_x = adv.boss_cam_x;
        adv.cam_y = adv.boss_cam_y;
        adv.px = ((unsigned int)adv.boss_col << 3) + 10;
        adv.py = adv.boss_floor_y - PLR_H;
        adv.safe_x = adv.px;
        adv.safe_y = adv.py;
        p_px[0] = (unsigned char)(adv.px - adv.cam_x);
        p_py[0] = (unsigned char)(adv.py - adv.cam_y);
        adv.chk_hit = 3;
    } else if (adv_cp_active && adv_cp_stage == stage && adv_cp_zone == adv.zone && adv_cp_x > 0) {
        adv.px = adv_cp_x;
        adv.py = adv_cp_y;
        adv.safe_x = adv_cp_x;
        adv.safe_y = adv_cp_y;
        adv_snap_cam_b2();
        if (!adv.has_portal && nrows <= 26 && adv.cam_x >= adv.boss_cam_x) adv.cam_x = adv.boss_cam_x - 8;
        p_px[0] = (unsigned char)(adv.px - adv.cam_x);
        p_py[0] = (unsigned char)(adv.py - adv.cam_y);
        adv.chk_hit = (adv.chk2_x > 0 && adv_cp_x == adv.chk2_x && adv_cp_y == adv.chk2_y) ? 3 : 1;
    } else {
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

    for (c = 0; c < MAX_ADV_ENEMIES; c++) {
        if (adv_boss_rush || (adv.chk_hit && adv.en_type[c] != EN_NONE && (adv.en_x[c] + 16 < adv_cp_x))) {
            adv.en_type[c] = EN_NONE;
        }
    }
    for (c = 0; c < MAX_ADV_HAZARDS; c++) {
        if (adv_boss_rush) adv.ah_active[c] = 0;
        fb_tick[c] = 0;
    }

    /* Map dedicated PT1 banks: 2=Yuki-Onna, 3=Tsuchigumo, 4=Oni, 5=Gashadokuro, 8=9-Tail Fox, 11=Orochi, 1=default.
       Map PT0 bank 6 (Gashadokuro IDLE) or bank 9 (Yamata-no-Orochi) on giant BG boss zones, else bank 0. */
    {
        unsigned char bt = adv_boss_tbl[stage].type;
        mmc1_set_chr1((bt == BOSS_YUKIONNA) ? 2 :
                      ((bt == BOSS_TSUCHIGUMO) ? 3 :
                       ((bt == BOSS_ONI) ? 4 :
                        ((bt == BOSS_GASHADOKURO) ? 5 :
                         ((bt == BOSS_TAMAMO || bt == BOSS_YUKIMURA) ? 8 :
                          ((bt == BOSS_OROCHI_FULL) ? 11 : 1))))));
        if (bt == BOSS_GASHADOKURO && !adv.has_portal) {
            MMC1_SET_CHR0(6);
            /* Clear boss chamber interior so stuck femurs are the only Kraid platforms */
            for (zp_i = 1; zp_i < 22; zp_i++) {
                off = (unsigned int)zp_i << 8;
                for (c = (unsigned char)(adv.boss_col + 1); c < (unsigned char)(adv.boss_col + 31); c++) {
                    arena_map[off + c] = TILE_EMPTY;
                }
            }
            /* Stamp full-height 13x21 Gashadokuro BG skeleton on right side (cols +18..+30, world rows 1..21) */
            for (zp_i = 0; zp_i < GASHA_TH; zp_i++) {
                zp_sy = (unsigned char)(zp_i + 4); /* screen row 4..24 */
                off = (unsigned int)(zp_i + 1) << 8;
                for (zp_sx = 0; zp_sx < GASHA_TW; zp_sx++) {
                    c = (unsigned char)(adv.boss_col + 18 + zp_sx);
                    arena_map[off + c] = gasha_tile_map[zp_i][zp_sx];
                    sh = (unsigned char)((c & 2) | ((zp_sy & 2) << 1));
                    aidx = ((unsigned int)(zp_sy >> 2) << 6) | (c >> 2);
                    adv_attrs[aidx] |= (unsigned char)(3 << sh);
                }
            }
        } else if (bt == BOSS_OROCHI_FULL && !adv.has_portal) {
            MMC1_SET_CHR0(9);
        } else {
            MMC1_SET_CHR0(0);
        }
    }

    if (!adv.has_portal) {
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
        if (adv_boss_rush) {
            adv.boss_lock = 1;
            adv_c_lock = 1;
            adv.boss_active = 1;
            adv.boss_drop = 0;
            if (nrows > 26 && adv.boss_x >= adv.px && adv.boss_x < adv.px + 48) {
                adv.boss_x = adv.boss_cam_x + 212;
            }
        }
    }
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
    if (adv.cols > 64) {
        for (c = c0; (unsigned int)c < (unsigned int)c0 + ncols && c < adv.cols; c += 4) {
            unsigned char nc = c & 63;
            unsigned char acol = (nc & 31) >> 2;
            unsigned int aadr = ((nc & 32) ? 0x27C0 : 0x23C0) + acol;
            unsigned char ar;
            for (ar = 0; ar < 8; ar++) {
                vram_adr(aadr + ((unsigned int)ar << 3));
                vram_put(adv_attrs[((unsigned int)ar << 6) + (c >> 2)]);
            }
        }
    } else {
        vram_adr(0x23C0);
        vram_write(adv_attrs, 64);
        vram_adr(0x27C0);
        vram_write(adv_attrs + 64, 64);
    }
    for (w = r0; (unsigned int)w < (unsigned int)r0 + 30; w++) {
        R = (unsigned char)(((unsigned int)w + ARENA_ROW_OFF) % 30);
        for (c = c0; (unsigned int)c < (unsigned int)c0 + ncols && c < adv.cols; c++) {
            unsigned int base = (c & 32) ? NAMETABLE_B : NAMETABLE_A;
            vram_adr(base + ((unsigned int)R << 5) + (c & 31));
            vram_put(arena_map[((unsigned int)w << ((adv.cols > 64) ? 7 : 6)) + c]);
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

