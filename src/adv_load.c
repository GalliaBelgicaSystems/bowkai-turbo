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

#include "adventure_levels.h"

static const unsigned char * const adv_stage_rles[ADV_STAGE_COUNT] = {
    adv_stage_0_rle,
    adv_stage_1_rle,
    adv_stage_2_rle,
    adv_stage_3_rle
};

static const char * const adv_stage_names[ADV_STAGE_COUNT] = {
    "BAMBOO GAUNTLET",
    "ONI CITADEL",
    "MIST TEMPLE",
    "DEMON SPIRE"
};

static const AdvEnDef adv_en_tbl[2][8] = {
    {
        { EN_SLIME,  88,  192,  1, 64,  118, 0 },
        { EN_BAT,    200, 148,  1, 168, 248, 0 },
        { EN_SLIME,  376, 192, -1, 352, 414, 0 },
        { EN_ARCHER, 440, 88,   0, 0,   0,  45 },
        { EN_BAT,    496, 120,  1, 464, 560, 0 },
        { EN_SLIME,  532, 208,  1, 528, 560, 0 },
        { EN_ARCHER, 656, 136,  0, 0,   0,  60 },
        { EN_BAT,    710, 112, -1, 664, 752, 0 }
    },
    {
        { EN_SLIME,  104, 208,  1, 84,  134, 0 },
        { EN_ARCHER, 152, 120,  0, 0,   0,  40 },
        { EN_BAT,    248, 144,  1, 208, 296, 0 },
        { EN_SLIME,  384, 208, -1, 364, 414, 0 },
        { EN_BAT,    440, 112,  1, 368, 496, 0 },
        { EN_ARCHER, 512, 184,  0, 0,   0,  55 },
        { EN_SLIME,  560, 208,  1, 532, 598, 0 },
        { EN_BAT,    688, 112, -1, 620, 744, 0 }
    }
};

static const AdvEnDef adv_haz_tbl[2][3] = {
    {
        { 1, 224, 188,  1, 196, 264, 0 },
        { 1, 576, 160,  1, 552, 640, 0 },
        { 1, 700, 180, -1, 660, 744, 0 }
    },
    {
        { 1, 192, 176,  1, 160, 248, 0 },
        { 1, 480, 184, -1, 448, 528, 0 },
        { 1, 640, 184,  1, 608, 712, 0 }
    }
};

static const AdvPupDef adv_pup_tbl[2][5] = {
    {
        { PUP_SHIELD, 172, 64  },
        { PUP_BOMB,   392, 88  },
        { PUP_HEART,  460, 112 },
        { PUP_WINGS,  608, 128 },
        { PUP_HEART,  740, 64  }
    },
    {
        { PUP_SHIELD, 156, 56  },
        { PUP_DRILL,  332, 192 },
        { PUP_HEART,  408, 88  },
        { PUP_BOLT,   580, 88  },
        { PUP_HEART,  732, 88  }
    }
};

const char *adv_stage_name_b2(unsigned char stage) {
    if (stage >= ADV_STAGE_COUNT) stage = 0;
    return adv_stage_names[stage];
}

static void adv_char_to_tile_col(char ch, unsigned char *tile, unsigned char *col) {
    switch (ch) {
        case '#': *tile = TILE_STONE_TOP; *col = COL_SOLID;   break;
        case '%': *tile = TILE_STONE;     *col = COL_SOLID;   break;
        case '=': *tile = TILE_WOOD;      *col = COL_SOLID;   break;
        case '|': *tile = TILE_PILLAR;    *col = COL_SOLID;   break;
        case '*': *tile = TILE_CRACKED;   *col = COL_CRACKED; break;
        case '-': *tile = TILE_BRIDGE;    *col = COL_ONEWAY;  break;
        case '^': *tile = TILE_SPIKE_UP;  *col = COL_SPIKE;   break;
        case 'v': *tile = TILE_SPIKE_DN;  *col = COL_SPIKE;   break;
        case 'O': *tile = TILE_PORTAL;    *col = COL_PORTAL;  break;
        case 'L': *tile = TILE_LANTERN;   *col = COL_EMPTY;   break;
        case 'B': *tile = TILE_BAMBOO;    *col = COL_EMPTY;   break;
        case 'F': *tile = TILE_BAMBOO_LF; *col = COL_EMPTY;   break;
        case 'W': *tile = TILE_SHOJI;     *col = COL_EMPTY;   break;
        case 'T': *tile = TILE_TORII_L;   *col = COL_EMPTY;   break;
        case 'M': *tile = TILE_TORII_M;   *col = COL_EMPTY;   break;
        case 'R': *tile = TILE_TORII_R;   *col = COL_EMPTY;   break;
        case 'P': *tile = TILE_TORII_P;   *col = COL_EMPTY;   break;
        case '/': *tile = TILE_ROOF_L;    *col = COL_EMPTY;   break;
        case '\\':*tile = TILE_ROOF_R;    *col = COL_EMPTY;   break;
        case 'A': *tile = TILE_MOUNT;     *col = COL_EMPTY;   break;
        default:  *tile = TILE_EMPTY;     *col = COL_EMPTY;   break;
    }
}

static unsigned char adv_tile_pal(unsigned char t) {
    if (t == TILE_STONE_TOP || t == TILE_STONE || t == TILE_CRACKED || t == TILE_BAMBOO || t == TILE_BAMBOO_LF || t == TILE_MOUNT)
        return 1;
    if (t == TILE_SPIKE_UP || t == TILE_SPIKE_DN || t == TILE_PILLAR || t == TILE_PORTAL)
        return 2;
    if (t == TILE_STAR_FULL || t == TILE_AMMO_FULL || t == TILE_HEART_FULL)
        return 3;
    return 0;
}

static unsigned char adv_tile_at_sr(unsigned char sr, unsigned char c) {
    if (sr < ARENA_ROW_OFF) return TILE_EMPTY;
    if (sr == 29) {
        return (arena_map[(25 << 7) + c] == COL_EMPTY) ? TILE_EMPTY : TILE_STONE;
    }
    return adv_tiles[((unsigned int)(sr - ARENA_ROW_OFF) << 7) + c];
}

void adv_load_stage_b2(unsigned char stage) {
    const unsigned char *rle;
    unsigned char r, c, t, col, cnt, p2, sr, sh, aidx;
    unsigned char *p;
    unsigned int off = 0;

    p = (unsigned char *)0x6D00;
    for (off = 0; off < sizeof(AdvState); off++) p[off] = 0;
    for (off = 0; off < 256; off++) adv_attrs[off] = 0;

    if (stage >= ADV_STAGE_COUNT) stage = 0;
    adv.stage = stage;
    adv.hp = ADV_MAX_HP;

    rle = adv_stage_rles[stage];
    r = 0; c = 0; off = 0;
    while (*rle) {
        cnt = *rle++;
        adv_char_to_tile_col((char)(*rle++), &t, &col);
        p2 = (t != TILE_EMPTY) ? adv_tile_pal(t) : 0;
        while (cnt-- && off < (ARENA_ROWS * ADV_COLS)) {
            arena_map[off] = col;
            adv_tiles[off] = t;
            if (p2 != 0) {
                sr = r + ARENA_ROW_OFF;
                sh = (unsigned char)(((sr & 2) << 1) | (c & 2));
                aidx = (unsigned char)(((sr >> 2) << 5) | (c >> 2));
                adv_attrs[aidx] = (unsigned char)((adv_attrs[aidx] & ~(3 << sh)) | (p2 << sh));
            }
            off++;
            c++;
            if (c == ADV_COLS) { c = 0; r++; }
        }
    }

    /* Bottom row 29 border sits in top quadrant of attr row 7 matching row 25 solid floor (Pal 1) */
    off = 25U << 7;
    for (c = 0; c < ADV_COLS; c++) {
        if (arena_map[off + c] != COL_EMPTY) {
            sh = (unsigned char)(c & 2);
            aidx = (unsigned char)((7 << 5) | (c >> 2));
            adv_attrs[aidx] = (unsigned char)((adv_attrs[aidx] & ~(3 << sh)) | (1 << sh));
        }
    }
    /* Preserve HUD top-row Palette 3 (low nibble = $F) across all 128 streamed columns / both nametables */
    for (c = 0; c < 32; c++) {
        adv_attrs[c] = (unsigned char)((adv_attrs[c] & 0xF0) | 0x0F);
    }

    adv.px = 24;
    adv.safe_x = 24;
    adv.safe_y = 186;
    p_active[0] = SLOT_HUMAN;
    p_alive[0] = 1;
    p_px[0] = 24;
    p_py[0] = 186;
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

    for (c = 0; c < 8; c++) {
        const AdvEnDef *e = (stage < 2) ? &adv_en_tbl[stage][c] : &adv_gen_en_tbl[stage - 2][c];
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
    for (c = 0; c < 3; c++) {
        const AdvEnDef *hz = (stage < 2) ? &adv_haz_tbl[stage][c] : &adv_gen_haz_tbl[stage - 2][c];
        adv.ah_active[c] = hz->type;
        adv.ah_x[c]      = hz->x;
        adv.ah_y[c]      = hz->y;
        adv.ah_vx[c]     = hz->vx;
        adv.ah_minx[c]   = hz->minx;
        adv.ah_maxx[c]   = hz->maxx;
    }
    for (c = 0; c < 5; c++) {
        const AdvPupDef *pu = (stage < 2) ? &adv_pup_tbl[stage][c] : &adv_gen_pup_tbl[stage - 2][c];
        adv.ap_type[c] = pu->type;
        adv.ap_x[c]    = pu->x;
        adv.ap_y[c]    = pu->y;
    }

    if (stage == 0) {
        adv.boss_type = BOSS_TENGU;
        adv.boss_hp = 6;
        adv.boss_max_hp = 6;
        adv.boss_x = 936;
        adv.boss_y = 84;
        adv.boss_vx = -1;
        adv.boss_vy = 1;
        adv.boss_tmr = 50;
    } else if (stage == 1) {
        adv.boss_type = BOSS_SHOGUN;
        adv.boss_hp = 8;
        adv.boss_max_hp = 8;
        adv.boss_x = 944;
        adv.boss_y = 168;
        adv.boss_vx = -1;
        adv.boss_vy = 0;
        adv.boss_tmr = 55;
    } else if (stage == 2) {
        adv.boss_type = BOSS_OROCHI;
        adv.boss_hp = 8;
        adv.boss_max_hp = 8;
        adv.boss_x = 944;
        adv.boss_y = 176;
        adv.boss_vx = -1;
        adv.boss_vy = 0;
        adv.boss_tmr = 48;
    } else {
        adv.boss_type = BOSS_TAMAMO;
        adv.boss_hp = 10;
        adv.boss_max_hp = 10;
        adv.boss_x = 944;
        adv.boss_y = 168;
        adv.boss_vx = -2;
        adv.boss_vy = 0;
        adv.boss_tmr = 45;
    }
}

static void adv_write_vram_cols(unsigned char c_start, unsigned char count) {
    unsigned char i, r, nt, nc;
    unsigned int base;
    unsigned char col_buf[27];

    for (i = 0; i < count; i++) {
        unsigned char c = c_start + i;
        if (c >= ADV_COLS) break;
        nt = (c & 32) ? 1 : 0;
        nc = c & 31;
        base = nt ? NAMETABLE_B : NAMETABLE_A;
        for (r = 0; r < ARENA_ROWS; r++) {
            col_buf[r] = adv_tiles[((unsigned int)r << 7) + c];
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
                vram_put(adv_attrs[((unsigned int)ar << 5) + gcol]);
            }
        }
    }
}

void adv_draw_init_vram_b2(void) {
    vram_adr(NAMETABLE_B);
    vram_fill(TILE_EMPTY, 960);
    vram_adr(NTADR_B(0, 2));
    vram_fill(TILE_DIVIDER, 32);
    adv_write_vram_cols(0, 34);
    adv.last_cam_col = 0;
}

void adv_restore_view_vram_b2(void) {
    unsigned char c0 = (unsigned char)(adv.cam_x >> 3);
    adv_write_vram_cols(c0, 34);
}

static void adv_put_nt_tile(unsigned char col, unsigned char row, unsigned char tile) {
    unsigned int base = (col & 32) ? NAMETABLE_B : NAMETABLE_A;
    vram_adr(base + ((unsigned int)row << 5) + (col & 31));
    vram_put(tile);
}

void adv_draw_banner_b2(const char *line1, const char *line2) {
    unsigned char c0 = (unsigned char)(adv.cam_x >> 3);
    unsigned char len1 = 0, len2 = 0, x1, x2, r, i;
    const char *p;

    p = line1; while (*p++) len1++;
    p = line2; while (*p++) len2++;

    for (r = 12; r <= 16; r++) {
        unsigned char fill = (r == 12 || r == 16) ? TILE_DIVIDER : TILE_EMPTY;
        for (i = 0; i < 24; i++) {
            adv_put_nt_tile((unsigned char)(c0 + 4 + i), r, fill);
        }
    }
    if (len1 > 0) {
        x1 = (32 - len1) >> 1;
        for (i = 0; i < len1; i++) {
            adv_put_nt_tile((unsigned char)(c0 + x1 + i), 13, (unsigned char)line1[i]);
        }
    }
    if (len2 > 0) {
        x2 = (32 - len2) >> 1;
        for (i = 0; i < len2; i++) {
            adv_put_nt_tile((unsigned char)(c0 + x2 + i), 15, (unsigned char)line2[i]);
        }
    }
}
