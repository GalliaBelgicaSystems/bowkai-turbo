/* BANK4: Adventure RLE unpacker — executes from the same switchable bank
   that holds the stage RLE (src/adv_rle.c), so it reads data directly with
   no bank switch inside. Invoked via the tiny fixed-bank trampoline
   adv_decode_rle_fixed() which maps BANK4, calls here, then restores BANK2.
   Tables below are const (RODATA4); function autos live on the shared C
   stack (compiled without -Cl; see Makefile). */
#include "game.h"

/* Per-stage biome decoration, indexed by stage (no stage-number tests). */
static const unsigned char u_biome_top[ADV_STAGE_COUNT] = {
    TILE_STONE_TOP, TILE_CASTLE_TOP, TILE_SNOW_TOP, TILE_SAND_TOP,
    TILE_CASTLE_TOP, TILE_STONE_TOP, TILE_SNOW_TOP, TILE_SAND_TOP,
    TILE_CASTLE_TOP, TILE_SAND_TOP, TILE_SNOW_TOP,
    TILE_STONE_TOP
};
static const unsigned char u_biome_fill[ADV_STAGE_COUNT] = {
    TILE_STONE, TILE_CASTLE_FILL, TILE_SNOW_FILL, TILE_SAND_FILL,
    TILE_CASTLE_FILL, TILE_STONE, TILE_SNOW_FILL, TILE_SAND_FILL,
    TILE_CASTLE_FILL, TILE_SAND_FILL, TILE_SNOW_FILL,
    TILE_STONE
};
/* Ceiling icicles (snow) and cactus picks (desert) per stage. */
static const unsigned char u_icicle[ADV_STAGE_COUNT] = { 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0 };
static const unsigned char u_cactus[ADV_STAGE_COUNT] = { 0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0 };

/* Stage RLE lives in BANK4 with this unpacker; only this file may read it.
   (Declared here instead of game.h so no other bank can touch it.) */
extern const unsigned char adv_stage_0_rle[];
extern const unsigned char adv_stage_1_rle[];
extern const unsigned char adv_stage_2_rle[];
extern const unsigned char adv_stage_3_rle[];
extern const unsigned char adv_stage_4_rle[];
extern const unsigned char adv_stage_5_rle[];
extern const unsigned char adv_stage_6_rle[];
extern const unsigned char adv_stage_7_rle[];
extern const unsigned char adv_stage_8_rle[];
extern const unsigned char adv_stage_9_rle[];
extern const unsigned char adv_stage_10_rle[];
extern const unsigned char adv_stage_11_rle[];

static const unsigned char * const u_rle_tbl[ADV_STAGE_COUNT] = {
    adv_stage_0_rle, adv_stage_1_rle, adv_stage_2_rle, adv_stage_3_rle,
    adv_stage_4_rle, adv_stage_5_rle, adv_stage_6_rle, adv_stage_7_rle,
    adv_stage_8_rle, adv_stage_9_rle, adv_stage_10_rle, adv_stage_11_rle
};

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

static unsigned char u_tile_pal(unsigned char t) {
    if (t == TILE_STONE_TOP || t == TILE_STONE || (t >= TILE_CRACKED && t <= TILE_SAND_FILL) ||
        t == TILE_BAMBOO || t == TILE_BAMBOO_LF || t == TILE_MOUNT)
        return 1;
    if ((t >= TILE_SPIKE_UP && t <= TILE_PORTAL) || t == TILE_ICICLE_DN)
        return 2;
    if (t == TILE_STAR_FULL || t == TILE_AMMO_FULL || t == TILE_HEART_FULL)
        return 3;
    return 0;
}

void adv_decode_bank4(unsigned char stage, unsigned char ncols, unsigned char nrows) {
    const unsigned char *rle;
    unsigned char r, c, t, cnt, p2, sr, sh;
    unsigned int aidx;
    unsigned char tall;
    if (stage >= ADV_STAGE_COUNT) stage = 0;
    rle = u_rle_tbl[stage];
    tall = (nrows > 26);
    r = 0; c = 0;
    while (*rle) {
        cnt = *rle++;
        t = u_char_to_tile(stage, (char)(*rle++));
        p2 = (t != TILE_EMPTY) ? u_tile_pal(t) : 0;
        while (cnt-- && r < nrows) {
            if (tall) arena_map[((unsigned int)r << 6) + c] = t;
            else arena_map[((unsigned int)r << 8) + c] = t;
            if (p2 != 0) {
                if (tall) {
                    /* World row r lives at NT row (r+3)%30. The tile area is
                       only 30 rows (rows 30-31 are the attribute table), so
                       the tall camera stays tile-aligned and shows exactly 30
                       consecutive rows -- the cycle is exact, no seam row.
                       Attrs mirror the tall 64-byte-per-NT buffer
                       (nt*64 + arow*8 + acol). */
                    sr = (unsigned char)((r + ARENA_ROW_OFF) % 30);
                    sh = (unsigned char)(((sr & 2) << 1) | (c & 2));
                    aidx = (((unsigned int)(sr >> 2) & 7) << 3) | ((c & 31) >> 2) |
                           ((c & 32) ? 64 : 0);
                } else {
                    sr = r + ARENA_ROW_OFF;
                    sh = (unsigned char)(((sr & 2) << 1) | (c & 2));
                    aidx = (((unsigned int)sr >> 2) << 6) | (c >> 2);
                }
                adv_attrs[aidx] = (unsigned char)((adv_attrs[aidx] & ~(3 << sh)) | (p2 << sh));
            }
            c++;
            if (c == ncols) { c = 0; r++; }
        }
    }
}
