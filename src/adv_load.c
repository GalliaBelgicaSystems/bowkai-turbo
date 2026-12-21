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
#define ADV_OV_CHR0
#include "adv_overrides.h"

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
    /* Stage 1 (Tengu Sakura Vale, Japanese village): Daitengu airborne opener (48x48) */
    { BOSS_TENGU,      6,  160, 72,  -1, 1, 50, 0 },
    /* Stage 2 (Oni Bamboo Hills, Japanese bamboo outskirts): Oni club-smash & jump-slam (48x48) */
    { BOSS_ONI,        8,  168, 152, -1, 0, 38, BOSS_F_GND },
    /* Stage 3 (Tsuchigumo Shrine, Japanese mountain shrine): Tsuchigumo crawling web spider (48x48) */
    { BOSS_TSUCHIGUMO, 8,  104, 72,  -1, 1, 44, 0 },
    /* Stage 4 (Demon Spire, desert ruins): Tamamo-no-Mae 9-tailed fox (48x48) */
    { BOSS_TAMAMO,     10, 168, 152, -2, 0, 35, BOSS_F_GND | BOSS_F_YFLOOR },
    /* Stage 5 (Frost Temple, snow & ice): Yuki-Onna floating bullet-hell ice spirit (48x48) */
    { BOSS_YUKIONNA,   10, 160, 72,  -1, 1, 44, BOSS_F_YFLOOR },
    /* Stage 6 (Sky Shrine, celestial clouds): Raijin Thunder God (48x48) */
    { BOSS_RAIJIN,     10, 160, 52,  -2, 0, 38, BOSS_F_YFLOOR },
    /* Stage 7 (Tiger Lair): Gashadokuro full-height Kraid-style giant skeleton */
    { BOSS_GASHADOKURO, 12, 160, 48,   0, 0, 18, 0 },
    /* Stage 8 (Crimson Keep): Yamata-no-Orochi full-screen 8-headed hydra in BG */
    { BOSS_OROCHI_FULL, 12,  22, 98,   0, 0, 44, 0 },
    /* Stage 9 (Iron Pagoda, Japanese pagoda): Nure-onna flying hole-to-hole serpent (48x48) */
    { BOSS_NUREONNA,   12, 164, 72,   0, 0, 28, BOSS_F_YFLOOR },
    /* Stage 10 (Ember Dunes, volcanic cavern): Ushi-oni Armored Ox-Spider (48x48) */
    { BOSS_USHIONI,    12, 168, 152, -1, 0, 36, BOSS_F_GND | BOSS_F_YFLOOR },
    /* Stage 11 (Winter Palace, snow & ice): Kamaitachi Twin Sickle-Weasels (48x48) */
    { BOSS_KAMAITACHI, 12, 160, 152, -2, 0, 30, BOSS_F_GND | BOSS_F_YFLOOR },
    /* Stage 12 (Sky Ascent, summit finale): Otakemaru Demon Emperor (48x48 Final Boss!) */
    { BOSS_OTAKEMARU,  14, 152, 48,  -2, 0, 30, BOSS_F_YFLOOR }
};

/* Tile mapping lives in the BANK4 unpacker (src/adv_unpack.c: u_char_to_tile /
   u_tile_pal / u_biome_*); the banked RLE decode is the single converter so
   the two copies cannot drift. Only the row-29 VRAM helper stays here. */
/* Tile solidity uses the shared collision LUT (classes 4/5 are solid), plus
   custom CHR0 solid range [0x60 .. adv_rbounds[0]-1] for custom tileset stages. */
static unsigned int adv_row_off_b2(unsigned char r) {
    if (adv.rows <= 26) return (unsigned int)r << 8;
    if (adv.cols > 96)  return (unsigned int)r << 7;
    if (adv.cols > 64)  return ((unsigned int)r << 6) + ((unsigned int)r << 5);
    return (unsigned int)r << 6;
}

static unsigned char adv_tile_solid_b2(unsigned char t) {
    if (t == TILE_CRUMBLE || t == TILE_ICE) return 1;
    if (adv_custom_chr && t >= 0x60 && t < adv_rbounds[0]) return 1;
    if (adv_custom_chr == 7 && t >= 0xB4 && t < 0xBE) return 1;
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

static void set_chr0_b2(unsigned char b) {
    MMC1_SET_CHR0(b);
}

void adv_load_stage_b2(unsigned char stage) {
    unsigned char c, ncols, nrows, sh;
    unsigned char *p;
    unsigned int off = 0, aidx;
    const AdvBossDef *bs;

    p = (unsigned char *)0x7C00;
    memfill(p, 0, sizeof(AdvState));
    audio_pump_fixed();
    memfill(adv_attrs, 0, 512);
    audio_pump_fixed();

    (void)adv_stage_cols;
    if (stage >= ADV_STAGE_COUNT) stage = 0;
    adv.stage = stage;
    adv.zone = (adv_boss_rush || !adv_has_zone0[stage]) ? 1 : adv_zone_cur;
    adv.hp = ADV_MAX_HP;

    /* Detect custom CHR0 tileset bank (>= 48) & load dynamic role bounds before decode (reuses c, sh).
       In Boss Rush on giant-BG boss stages (7=Gashadokuro, 8=Orochi), keep legacy BG CHR bank active. */
    c = (unsigned char)((stage << 1) | (adv.zone ? 1 : 0));
    adv_custom_chr = (adv_chr0_ov[c] >= 48 && adv_chr0_ov[c] != 0xFF && !(adv_boss_rush && adv.zone && (stage == 6 || stage == 7)))
                     ? ((adv_chr0_ov[c] >= 58) ? 3 : ((adv_chr0_ov[c] == 51) ? 7 : ((adv_chr0_ov[c] == 52) ? 11 : ((adv_chr0_ov[c] == 53) ? 19 : 1)))) : 0;
    for (sh = 0; sh < 6; sh++) {
        adv_rbounds[sh] = adv_custom_chr ? adv_rb_ov[c][sh] : 0x60;
    }
    adv.boss_x = 0;

    /* Banked decode: maps BANK4 (Zone 1) or BANK6 (Zone 0), fills adv.* metadata/entities & unpacks RLE,
       then applies custom stamps/horizon from BANK12 inside adv_decode_rle_fixed. */
    adv_decode_rle_fixed(stage, adv.zone);
    audio_pump_fixed();
    bank_call_b13(0);
    audio_pump_fixed();
    ncols = adv.cols;
    nrows = adv.rows;
    if (!adv.has_portal) {
        unsigned int max_cx = (unsigned int)ncols * 8 - 256;
        unsigned int want_cx = ((unsigned int)adv.boss_col) << 3;
        adv.boss_cam_x = (want_cx > max_cx) ? max_cx : want_cx;
    }

    /* Bottom row 29 border sits in top quadrant of attr row 7 matching row 25 solid floor (Pal 1).
       Flat-only, legacy tilesets only: custom CHR stages already wrote row 25's exact palette there. */
    if (nrows <= 26 && !adv_custom_chr) {
        off = 25U << 8;
        for (c = 0; c < ncols; c++) {
            if (arena_map[off + c] != TILE_EMPTY && arena_map[off + c] != TILE_ICICLE_DN) {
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
        unsigned char bc = (adv.boss_col + ((ncols <= 32) ? 8 : ((nrows > 26) ? 2 : 4)) < ncols) ?
            (unsigned char)(adv.boss_col + ((ncols <= 32) ? 8 : ((nrows > 26) ? 2 : 4))) : (unsigned char)(ncols - 1);
        signed char r;
        adv.boss_floor_y = (unsigned int)nrows * 8 + 16;
        if (ncols <= 32) {
            /* Stage 12 proof summit sits above the shaft (cols 1..29); skip HUD
               rows 0-2 and scan down at col 9 to find the solid summit floor. */
            for (r = 3; r < (signed char)nrows; r++) {
                unsigned char rr = (unsigned char)r;
                unsigned char t = arena_map[adv_row_off_b2(rr) + bc];
                if (adv_tile_solid_b2(t)) {
                    adv.boss_floor_y = (unsigned int)ARENA_Y_TOP + ((unsigned int)rr << 3);
                    break;
                }
            }
        } else if (nrows > 26) {
            /* Tall/wide stages: boss chambers can sit at Summit (r=25), Mid-Sky (r=30..33),
               or Bottom Abyss (r=nrows-5), with full-width gameplay tiers running above OR
               below the chamber! Every BOSS_CHAMBERS template has 21 empty rows above its
               floor at dx=2, whereas multi-tier tunnels are <=13 rows tall. */
            for (r = 18; r < (signed char)nrows; r++) {
                unsigned char rr = (unsigned char)r;
                if (adv_tile_solid_b2(arena_map[adv_row_off_b2(rr) + bc])) {
                    unsigned char k, ok = 1;
                    for (k = 1; k <= 14; k++) {
                        if (adv_tile_solid_b2(arena_map[adv_row_off_b2((unsigned char)(rr - k)) + bc])) {
                            ok = 0;
                            break;
                        }
                    }
                    if (ok) {
                        adv.boss_floor_y = (unsigned int)ARENA_Y_TOP + ((unsigned int)rr << 3);
                        break;
                    }
                }
            }
        } else {
            /* Flat stages place the boss floor at the bottom: scan up for first solid top. */
            for (r = (signed char)(nrows - 1); r >= 0; r--) {
                unsigned char rr = (unsigned char)r;
                unsigned char t = arena_map[adv_row_off_b2(rr) + bc];
                if (adv_tile_solid_b2(t)) {
                    unsigned char above = (r == 0) ? TILE_EMPTY : arena_map[adv_row_off_b2((unsigned char)(r - 1)) + bc];
                    if (!adv_tile_solid_b2(above)) {
                        adv.boss_floor_y = (unsigned int)ARENA_Y_TOP + ((unsigned int)rr << 3);
                        break;
                    }
                }
            }
        }
    }
    /* Flat stages (nrows <= 26) never scroll vertically (PPU scroll_y is fixed at 0),
       so boss_cam_y must stay 0 to keep sprite Y coordinates locked flush with the floor. */
    adv.boss_cam_y = 0;
    if (nrows > 26) {
        /* Tall: place the boss floor at screen y=200 (200px full open arena above),
           clamped into [ARENA_Y_TOP, max_camy] and tile-aligned so the 30-row
           nametable cycle stays exact. */
        signed int m = ((signed int)nrows * 8 - 216) & ~7;
        signed int want = (signed int)adv.boss_floor_y - 200;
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
            adv_attrs[c] = (adv_custom_chr & 2) ? 0x00 : (unsigned char)((adv_attrs[c] & 0xF0) | 0x0F);
        }
    }

    if (adv_boss_rush && !adv.has_portal) {
        adv.cam_x = adv.boss_cam_x;
        adv.cam_y = adv.boss_cam_y;
        adv.px = ((unsigned int)adv.boss_col << 3) + 10;
        adv.py = adv.boss_floor_y - PLR_H;
        adv.chk_hit = 3;
    } else if (adv_cp_active && adv_cp_stage == stage && adv_cp_zone == adv.zone && adv_cp_x > 0) {
        adv.px = adv_cp_x;
        adv.py = adv_cp_y;
        adv_snap_cam_b2();
        if (!adv.has_portal && nrows <= 26 && adv.cam_x >= adv.boss_cam_x) adv.cam_x = adv.boss_cam_x - 8;
        adv.chk_hit = (adv.chk2_x > 0 && adv_cp_x == adv.chk2_x && adv_cp_y == adv.chk2_y) ? 3 : 1;
    } else {
        if (!adv.px) {
            adv.px = 24;
            adv.py = (nrows > 26) ? (unsigned int)(24 + ((unsigned int)(nrows - 26) << 3) - 14) : 186;
            if (nrows > 26 || adv_custom_chr) {
                unsigned char lo = (nrows > 26) ? 2 : 1;
                for (c = (unsigned char)(nrows - 1); c >= lo; c--) {
                    if (adv_tile_solid_b2(arena_map[adv_row_off_b2(c) + 3]) &&
                        !adv_tile_solid_b2(arena_map[adv_row_off_b2((unsigned char)(c - 1)) + 3])) {
                        adv.py = (unsigned int)ARENA_Y_TOP + ((unsigned int)c << 3) - PLR_H;
                        break;
                    }
                }
            }
        }
        adv_snap_cam_b2();
    }
    adv.safe_x = adv.px;
    adv.safe_y = adv.py;
    p_px[0] = (unsigned char)(adv.px - adv.cam_x);
    p_py[0] = (unsigned char)(adv.py - adv.cam_y);
    p_active[0] = SLOT_HUMAN;
    p_alive[0] = 1;
    p_subx[0] = 0; p_suby[0] = 0;
    p_vx[0] = 0; p_vy[0] = 0;
    p_facing[0] = 0; p_aim[0] = DIR_E;
    p_ground[0] = 1; p_wall[0] = 0;
    p_coyote[0] = 0; p_jbuf[0] = 0; p_drop[0] = 0;
    p_draw[0] = 0; p_aim_lock[0] = 0; p_catch[0] = 0;
    p_ammo[0] = MAX_AMMO;
    p_anim[0] = 0; p_invuln[0] = 30;
    p_shield[0] = 0; p_wings[0] = 0; p_airjump[0] = 1;
    p_arrtype[0] = ARR_NORMAL; p_spec_cnt[0] = 0;
    p_dash[0] = 0; p_dash_cd[0] = 0;
    p_tap_dir[0] = 0; p_tap_tmr[0] = 0;
    p_duck[0] = 0; p_cloak[0] = 0; p_portal_cd[0] = 0;

    for (c = 0; c < MAX_ARROWS; c++) {
        a_state[c] = ARROW_FREE; a_kind[c] = ARR_NORMAL; a_bounce[c] = 0;
        if (c < MAX_PARTICLES) { pt_tmr[c] = 0; tr_alive[c] = 0; }
        if (c < MAX_BRAMBLES) {
            br_tmr[c] = 0;
            if (c >= 1) { p_active[c] = SLOT_OFF; p_alive[c] = 0; }
        }
        if (c < MAX_HAZARDS) { gh_active[c] = 0; h_active[c] = 0; }
    }
    br_active_cnt = 0;
    adv_br_pend = 0;
    pup_msg_tmr = 0;

    for (c = 0; c < MAX_ADV_ENEMIES; c++) {
        if (adv_boss_rush || (adv.chk_hit && (adv.en_x[c] + 16 < adv_cp_x))) {
            adv.en_type[c] = EN_NONE;
        }
        if (c < MAX_ADV_HAZARDS) {
            if (adv_boss_rush) adv.ah_active[c] = 0;
            fb_tick[c] = 0;
        }
    }

    /* Map PT1 bank 13 (Wanyudo + Flying Tengu) during level traversal, or the stage's Boss PT1
       bank immediately in Boss Rush. Map PT0 bank 14 (generic Japanese tileset) on Japanese
       stages (1, 2, 3, 6, 9, 12), bank 6/9 on giant BG boss zones, or bank 0 on Ice/Desert. */
    {
        static const unsigned char boss_chr1_tbl[18] = {
            1, 1, 1, 8, 1, 1, 1, 8, 2, 3, 4, 5, 11, 12, 24, 25, 26, 27
        };
        static const unsigned char hero_trav_b2[4] = { 13, 21, 22, 23 };
        static const unsigned char hero_r2_b2[4]   = { 52, 84, 88, 92 };
        static const unsigned char stage_chr0_tbl[ADV_STAGE_COUNT] = {
            14, 46, 47, 51, 51, 51, 52, 52, 52, 53, 53, 53
        };
        unsigned char bt = adv_boss_tbl[stage].type;
        unsigned char h = adv_hero & 3;
        unsigned char c1 = (adv_boss_rush && !adv.has_portal) ? ((bt < 18) ? boss_chr1_tbl[bt] : 1) : hero_trav_b2[h];
        mmc1_set_chr1(c1);
        if (adv_boss_rush && !adv.has_portal) mmc3_set_r2(hero_r2_b2[h]);
        else {
            mmc3_set_r4(R4_ADV_NINJA_LO);
            if (stage >= 3) {
                *(volatile unsigned char *)0x8000 = 3;
                *(volatile unsigned char *)0x8001 = (stage >= 9) ? R3_ADV_RAIJIN : ((stage >= 6) ? R3_ADV_SKEL : R3_ADV_ICE);
            }
        }
        c = stage_chr0_tbl[stage];
        if (!adv.has_portal) {
            if (bt == BOSS_GASHADOKURO) c = 6;
            else if (bt == BOSS_OROCHI_FULL) c = 9;
        }
        {
            unsigned char ovc = adv_chr0_ov[(unsigned char)((stage << 1) | (adv.has_portal ? 0 : 1))];
            if (ovc && !(adv_boss_rush && !adv.has_portal && (bt == BOSS_GASHADOKURO || bt == BOSS_OROCHI_FULL))) {
                c = (ovc == 0xFF) ? 0 : ovc;
            }
        }
        set_chr0_b2(c);
        if (adv_custom_chr && adv.rows <= 26) {
            if (!adv_boss_rush || adv.has_portal) {
                *(volatile unsigned char *)0x8000 = 5;
                *(volatile unsigned char *)0x8001 = 252;
            } else if (c1 == 1) {
                *(volatile unsigned char *)0x8000 = 5;
                *(volatile unsigned char *)0x8001 = 253;
            }
        }
        bank_call_b9(7);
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
            if (nrows > 26 && adv.boss_x >= adv.px && adv.boss_x < adv.px + 56) {
                adv.boss_x = adv.boss_cam_x + 196;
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
        audio_pump_fixed();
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
    vram_fill(TILE_EMPTY, 480);
    audio_pump_fixed();
    vram_fill(TILE_EMPTY, 480);
    audio_pump_fixed();
    vram_adr(NAMETABLE_B);
    vram_fill(TILE_EMPTY, 480);
    audio_pump_fixed();
    vram_fill(TILE_EMPTY, 480);
    audio_pump_fixed();
    if (adv.cols > 64) {
        for (c = (unsigned char)(c0 & 0xFC); (unsigned int)c < (unsigned int)c0 + ncols && c < adv.cols; c += 4) {
            unsigned char nc = c & 63;
            unsigned char acol = (nc & 31) >> 2;
            unsigned int aadr = ((nc & 32) ? 0x27C0 : 0x23C0) + acol;
            unsigned char ar;
            audio_pump_fixed();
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
        unsigned int ro = adv_row_off_b2(w);
        R = (unsigned char)(((unsigned int)w + ARENA_ROW_OFF) % 30);
        audio_pump_fixed();
        for (c = c0; (unsigned int)c < (unsigned int)c0 + ncols && c < adv.cols; c++) {
            unsigned int base = (c & 32) ? NAMETABLE_B : NAMETABLE_A;
            if (!(c & 7)) audio_pump_fixed();
            vram_adr(base + ((unsigned int)R << 5) + (c & 31));
            vram_put(arena_map[ro + c]);
        }
    }
    adv.last_cam_col = c0;
    adv.last_cam_row = r0;
    audio_pump_fixed();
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

