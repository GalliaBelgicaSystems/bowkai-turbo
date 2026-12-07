#include "game.h"

/* Bank 2: Adventure Mode Stage Loader, RLE Unpacker, Attr Precompute & Initial VRAM Draw */

typedef struct {
    unsigned char type;
    unsigned int  x;
    unsigned char y;
    signed char   vx;
    unsigned int  minx;
    unsigned int  maxx;
    unsigned char tmr;
} AdvEnDef;

typedef struct {
    unsigned char type;
    unsigned int  x;
    unsigned char y;
} AdvPupDef;

unsigned char adv_cp_active;
unsigned char adv_cp_stage;
unsigned int  adv_cp_x;
unsigned char adv_cp_y;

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

static const unsigned char biome_top[ADV_STAGE_COUNT] = {
    TILE_STONE_TOP, TILE_CASTLE_TOP, TILE_SNOW_TOP, TILE_SAND_TOP,
    TILE_CASTLE_TOP, TILE_STONE_TOP, TILE_SNOW_TOP, TILE_SAND_TOP
};
static const unsigned char biome_fill[ADV_STAGE_COUNT] = {
    TILE_STONE, TILE_CASTLE_FILL, TILE_SNOW_FILL, TILE_SAND_FILL,
    TILE_CASTLE_FILL, TILE_STONE, TILE_SNOW_FILL, TILE_SAND_FILL
};

static unsigned char adv_char_to_tile(unsigned char stage, char ch) {
    switch (ch) {
        case '#': return biome_top[stage];
        case '%': return biome_fill[stage];
        case '=': return TILE_WOOD;
        case '|': return TILE_PILLAR;
        case '*': return TILE_CRACKED;
        case '-': return TILE_BRIDGE;
        case '^': return TILE_SPIKE_UP;
        case 'v': return (stage == 2) ? TILE_ICICLE_DN : TILE_SPIKE_DN;
        case 'O': return TILE_PORTAL;
        case 'L': return TILE_LANTERN;
        case 'B': return (stage == 3) ? TILE_CACTUS : TILE_BAMBOO;
        case 'F': return (stage == 3) ? TILE_CACTUS : TILE_BAMBOO_LF;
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

static unsigned char adv_tile_pal(unsigned char t) {
    if (t == TILE_STONE_TOP || t == TILE_STONE || (t >= TILE_CRACKED && t <= TILE_SAND_FILL) ||
        t == TILE_BAMBOO || t == TILE_BAMBOO_LF || t == TILE_MOUNT)
        return 1;
    if ((t >= TILE_SPIKE_UP && t <= TILE_PORTAL) || t == TILE_ICICLE_DN)
        return 2;
    if (t == TILE_STAR_FULL || t == TILE_AMMO_FULL || t == TILE_HEART_FULL)
        return 3;
    return 0;
}

static unsigned char adv_tile_at_sr(unsigned char sr, unsigned char c) {
    if (sr < ARENA_ROW_OFF) return TILE_EMPTY;
    if (sr == 29) {
        return arena_map[(25U << 8) + c];
    }
    return arena_map[((unsigned int)(sr - ARENA_ROW_OFF) << 8) + c];
}

void adv_load_stage_b2(unsigned char stage) {
    unsigned char c, ncols, sh;
    unsigned char *p;
    unsigned int off = 0, aidx;

    p = (unsigned char *)0x7C00;
    for (off = 0; off < sizeof(AdvState); off++) p[off] = 0;
    for (off = 0; off < 512; off++) adv_attrs[off] = 0;

    if (stage >= ADV_STAGE_COUNT) stage = 0;
    adv.stage = stage;
    adv.hp = ADV_MAX_HP;
    ncols = adv_stage_cols[stage];
    adv.cols = ncols;
    adv.boss_col = (unsigned char)(ncols - 32);
    adv.boss_cam_x = ((unsigned int)adv.boss_col) << 3;
    adv.chk_x = adv_stage_chk_x[stage];
    adv.chk_y = adv_stage_chk_y[stage];

    /* Banked decode: fixed-bank helper maps BANK4 (RLE), unpacks, restores BANK2. */
    adv_decode_rle_fixed(stage, ncols);

    /* Bottom row 29 border sits in top quadrant of attr row 7 matching row 25 solid floor (Pal 1) */
    off = 25U << 8;
    for (c = 0; c < ncols; c++) {
        if (arena_map[off + c] != TILE_EMPTY) {
            sh = (unsigned char)(c & 2);
            aidx = (7U << 6) | (c >> 2);
            adv_attrs[aidx] = (unsigned char)((adv_attrs[aidx] & ~(3 << sh)) | (1 << sh));
        }
    }
    /* Preserve HUD top-row Palette 3 (low nibble = $F) across all 256-stride streamed columns */
    for (c = 0; c < 64; c++) {
        adv_attrs[c] = (unsigned char)((adv_attrs[c] & 0xF0) | 0x0F);
    }

    if (adv_cp_active && adv_cp_stage == stage) {
        adv.px = adv_cp_x;
        adv.safe_x = adv_cp_x;
        adv.safe_y = adv_cp_y;
        p_py[0] = adv_cp_y;
        adv.cam_x = (adv_cp_x > 104) ? (adv_cp_x - 104) : 0;
        if (adv.cam_x >= adv.boss_cam_x) adv.cam_x = adv.boss_cam_x - 8;
        p_px[0] = (unsigned char)(adv.px - adv.cam_x);
        adv.chk_hit = 1;
    } else {
        adv.px = 24;
        adv.safe_x = 24;
        adv.safe_y = 186;
        p_px[0] = 24;
        p_py[0] = 186;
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
        const AdvEnDef *e = (stage < 2) ? &adv_en_tbl[stage][c] : &adv_gen_en_tbl[stage - 2][c];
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
    for (c = 0; c < MAX_ADV_HAZARDS; c++) {
        const AdvEnDef *hz = (stage < 2) ? &adv_haz_tbl[stage][c] : &adv_gen_haz_tbl[stage - 2][c];
        /* Firebar ROM packing (kind==2): x/y=pivot, vx=tick speed 1/2/4,
           minx=center_x, maxx=(radius<<8)|phase0, tmr=balls tag. The runtime
           (src/adventure.c) advances fb_tick and derives the phase; firebar.c
           holds only the baked arm table. Active 2/3 = ROM ball-count tag;
           every bar renders and collides as one tip ball. */
        if (hz->type == HZ_FIREBAR)
            adv.ah_active[c] = (hz->tmr >= 3) ? 3 : 2;
        else
            adv.ah_active[c] = hz->type;
        /* Firebar tick starts at 0; phase derives from tick + ROM start phase. */
        adv.ah_x[c]      = (hz->type == HZ_FIREBAR) ? 0 : hz->x;
        fb_tick[c]       = 0;
        adv.ah_y[c]      = hz->y;
        adv.ah_vx[c]     = hz->vx;
        adv.ah_minx[c]   = hz->minx;
        adv.ah_maxx[c]   = hz->maxx;
    }
    for (c = 0; c < MAX_ADV_PUPS; c++) {
        const AdvPupDef *pu = (stage < 2) ? &adv_pup_tbl[stage][c] : &adv_gen_pup_tbl[stage - 2][c];
        adv.ap_type[c] = pu->type;
        adv.ap_x[c]    = pu->x;
        adv.ap_y[c]    = pu->y;
    }

    adv.boss_x = adv.boss_cam_x + 176;
    if (stage == 0) {
        adv.boss_type = BOSS_TENGU;
        adv.boss_hp = 6;
        adv.boss_max_hp = 6;
        adv.boss_x = adv.boss_cam_x + 168;
        adv.boss_y = 84;
        adv.boss_vx = -1;
        adv.boss_vy = 1;
        adv.boss_tmr = 50;
        adv.boss_gnd = 0;
    } else if (stage == 1) {
        adv.boss_type = BOSS_SHOGUN;
        adv.boss_hp = 8;
        adv.boss_max_hp = 8;
        adv.boss_y = 168;
        adv.boss_vx = -1;
        adv.boss_vy = 0;
        adv.boss_tmr = 45;
        adv.boss_gnd = 1;
    } else if (stage == 2) {
        adv.boss_type = BOSS_OROCHI;
        adv.boss_hp = 8;
        adv.boss_max_hp = 8;
        adv.boss_y = 168;
        adv.boss_vx = -1;
        adv.boss_vy = 0;
        adv.boss_tmr = 42;
        adv.boss_gnd = 1;
    } else if (stage == 3) {
        adv.boss_type = BOSS_TAMAMO;
        adv.boss_hp = 10;
        adv.boss_max_hp = 10;
        adv.boss_y = 168;
        adv.boss_vx = -2;
        adv.boss_vy = 0;
        adv.boss_tmr = 35;
        adv.boss_gnd = 1;
    } else if (stage == 4) {
        /* Oda Nobunaga: Shuten-Doji art, relentless brawler (fast dash cycle) */
        adv.boss_type = BOSS_NOBUNAGA;
        adv.boss_hp = 10;
        adv.boss_max_hp = 10;
        adv.boss_y = 168;
        adv.boss_vx = -2;
        adv.boss_vy = 0;
        adv.boss_tmr = 38;
        adv.boss_gnd = 1;
    } else if (stage == 5) {
        /* Uesugi Kenshin: Daitengu art, swift aerial duelist */
        adv.boss_type = BOSS_KENSHIN;
        adv.boss_hp = 8;
        adv.boss_max_hp = 8;
        adv.boss_x = adv.boss_cam_x + 168;
        adv.boss_y = 84;
        adv.boss_vx = -2;
        adv.boss_vy = 1;
        adv.boss_tmr = 44;
        adv.boss_gnd = 0;
    } else if (stage == 6) {
        /* Takeda Shingen: Orochi art, patient hunter with faster volleys */
        adv.boss_type = BOSS_SHINGEN;
        adv.boss_hp = 10;
        adv.boss_max_hp = 10;
        adv.boss_y = 168;
        adv.boss_vx = -2;
        adv.boss_vy = 0;
        adv.boss_tmr = 36;
        adv.boss_gnd = 1;
    } else {
        /* Sanada Yukimura: Tamamo art, final master duelist */
        adv.boss_type = BOSS_YUKIMURA;
        adv.boss_hp = 12;
        adv.boss_max_hp = 12;
        adv.boss_y = 168;
        adv.boss_vx = -2;
        adv.boss_vy = 0;
        adv.boss_tmr = 30;
        adv.boss_gnd = 1;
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

void adv_draw_init_vram_b2(void) {
    unsigned char c0 = (unsigned char)(adv.cam_x >> 3);
    vram_adr(NAMETABLE_B);
    vram_fill(TILE_EMPTY, 960);
    vram_adr(NTADR_B(0, 2));
    vram_fill(TILE_DIVIDER, 32);
    adv_write_vram_cols(c0, 34);
    adv.last_cam_col = c0;
}

void adv_restore_view_vram_b2(void) {
    unsigned char c0 = (unsigned char)(adv.cam_x >> 3);
    adv_write_vram_cols(c0, 34);
}

static const char * const adv_stage_names[ADV_STAGE_COUNT] = {
    "BAMBOO GAUNTLET",
    "ONI CITADEL",
    "MIST TEMPLE",
    "DEMON SPIRE",
    "ASHEN MARKET",
    "SKY SHRINE",
    "TIGER LAIR",
    "CRIMSON KEEP"
};

const char *adv_stage_name_b2(unsigned char stage) {
    if (stage >= ADV_STAGE_COUNT) stage = 0;
    return adv_stage_names[stage];
}
