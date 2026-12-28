#include "game.h"
#include "arenas_content.h"

unsigned char puff_tmr[MAX_PUFFS];
unsigned char puff_x[MAX_PUFFS];
unsigned char puff_y[MAX_PUFFS];
unsigned char arena_chr0_cur;

/* Versus/Trials mode only uses $6000..$633F (32*26 = 832B) of WRAM for collision.
   Use $6400..$673F to cache the final composited 32x26 nametable (foreground +
   editor-placed scenic bg_stamps) so banner restores keep every backdrop intact. */
#define arena_nt_buf ((unsigned char *)0x6400)

/* Names live in this bank's RODATA, so they are copied out: callers in other
   banks would read the wrong data if we returned a pointer. */
static void arena_copy_str(char *out, unsigned char max, const char *s) {
    unsigned char i = 0;
    while (s[i] && i + 1 < max) { out[i] = s[i]; i++; }
    out[i] = '\0';
}

void arena_name_b3(unsigned char idx, char *out, unsigned char max) {
    if (idx >= ARENA_COUNT) idx = 0;
    arena_copy_str(out, max, arena_names[idx]);
}

void arena_menu_label_b3(unsigned char idx, char *out, unsigned char max) {
    if (idx >= ARENA_COUNT) { arena_copy_str(out, max, "CYCLE ALL   "); return; }
    arena_copy_str(out, max, arena_menu_labels[idx]);
}

static void char_to_tile_col(char ch, unsigned char *tile, unsigned char *col) {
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

static unsigned char tile_pal(unsigned char t) {
    if (t == TILE_STONE_TOP || t == TILE_STONE || t == TILE_CRACKED || t == TILE_BAMBOO || t == TILE_BAMBOO_LF || t == TILE_MOUNT)
        return 1; /* Jade / Stone / Bamboo */
    if (t == TILE_SPIKE_UP || t == TILE_SPIKE_DN || t == TILE_PILLAR || t == TILE_PORTAL)
        return 2; /* Steel / Spikes / Arcane Portal */
    if (t == TILE_STAR_FULL || t == TILE_AMMO_FULL)
        return 3; /* Gold */
    return 0;     /* Wood / Torii / Lantern / Bridge */
}

static unsigned char *ar_attr_ptr;
static unsigned char ar_st_pal;
static unsigned char ar_nt_row[32];
static void arena_apply_stamp_b3(unsigned char sid, unsigned char c0, unsigned char r0, unsigned char pal);

void load_arena_b3(unsigned char idx) {
    const char * const *rows;
    unsigned char r, c, t, col;
    unsigned char *nt_row = ar_nt_row;
    unsigned char *attr = adv_attrs;
    unsigned int off, bcnt, bi;

    if (idx >= ARENA_COUNT) idx = 0;
    arena_chr0_cur = arena_chr0_tbl[idx];
    for (c = 0; c < 6; c++) adv_rbounds[c] = arena_rbounds_tbl[idx][c];
    MMC1_SET_CHR0(arena_chr0_cur);
    {
        static const unsigned char r_hero_b3[4] = { 13, 21, 22, 23 };
        mmc1_set_chr1((game_mode == MODE_RANGE) ? r_hero_b3[adv_hero & 3] : 19);
    }
    if (arena_chr0_cur) pal_bg(arena_pal_tbl[idx]);
    rows = all_arenas[idx];
    arena_has_spikes = arena_has_spikes_tbl[idx];
    bcnt = arena_bg_cnt[idx];

    /* Clear attribute table and portal pair */
    for (c = 0; c < 64; c++) attr[c] = 0;
    portal_cnt = 0;

    /* 1. Populate arena_map ($6000) collision and foreground tiles */
    for (r = 0; r < ARENA_ROWS; r++) {
        off = (unsigned int)r << 5;
        for (c = 0; c < ARENA_COLS; c++) {
            char_to_tile_col(rows[r][c], &t, &col);
            arena_map[off + c] = col;
            nt_row[c] = t;
            if (col == COL_PORTAL && portal_cnt < 2) {
                portal_x[portal_cnt] = (c << 3) + 4;
                portal_y[portal_cnt] = (r << 3) + ARENA_Y_TOP + 4;
                portal_cnt++;
            }

            /* Attribute table uses 2x2 tile blocks (screen row = r + 3) */
            {
                unsigned char sr = r + ARENA_ROW_OFF;
                unsigned char pal = tile_pal(t);
                if (t != TILE_EMPTY && pal != 0) {
                    unsigned char aidx = ((sr >> 2) << 3) | (c >> 2);
                    unsigned char shift = ((sr & 2) << 1) | (c & 2);
                    attr[aidx] = (attr[aidx] & ~(3 << shift)) | (pal << shift);
                }
            }
        }
        if (!bcnt) {
            vram_adr(NTADR_A(0, r + ARENA_ROW_OFF));
            vram_write(nt_row, 32);
        } else {
            for (c = 0; c < 32; c++) arena_nt_buf[off + c] = nt_row[c];
        }
    }

    /* 2. Composite editor-placed scenic background stamps into empty cells & stream VRAM */
    if (bcnt) {
        unsigned int boff = arena_bg_off[idx];
        ar_attr_ptr = attr;
        for (bi = 0; bi < bcnt; bi++) {
            const unsigned char *st = arena_bg_stamps[boff + bi];
            arena_apply_stamp_b3(st[0], st[1], st[2], st[3]);
        }
        for (r = 0; r < ARENA_ROWS; r++) {
            vram_adr(NTADR_A(0, r + ARENA_ROW_OFF));
            vram_write(&arena_nt_buf[(unsigned int)r << 5], 32);
        }
    }

    /* Bottom border row 29 matches bottom row 25 wrap openings */
    vram_adr(NTADR_A(0, 29));
    for (c = 0; c < 32; c++) {
        nt_row[c] = (rows[25][c] == '.') ? TILE_EMPTY : TILE_STONE;
    }
    vram_write(nt_row, 32);
    for (c = 0; c < 32; c++) {
        if (nt_row[c] == TILE_STONE) {
            unsigned char aidx = ((29 >> 2) << 3) | (c >> 2);
            unsigned char shift = ((29 & 2) << 1) | (c & 2);
            attr[aidx] = (attr[aidx] & ~(3 << shift)) | (1 << shift);
        }
    }

    /* Keep rows 0..1 as Pal 3 (gold HUD) while preserving rows 2..3 attributes */
    for (c = 0; c < 8; c++) {
        attr[c] = (attr[c] & 0xF0) | 0x0F; /* bits 0..3 = Pal 3 for rows 0..1 */
    }

    vram_adr(0x23C0);
    vram_write(attr, 64);

    /* Position active players at spawn points */
    for (c = 0; c < MAX_PLAYERS; c++) {
        unsigned char sx = spawn_coords[idx][c][0] << 3;
        unsigned char sy = (spawn_coords[idx][c][1] << 3) + ARENA_Y_TOP;
        if (game_mode == MODE_TRIALS || game_mode == MODE_RANGE) {
            p_active[c] = (c == 0) ? SLOT_HUMAN : SLOT_OFF;
            p_alive[c]  = (c == 0) ? 1 : 0;
            if (game_mode == MODE_RANGE && c == 0) {
                sx = 16;
                sy = 208;
            }
        } else {
            p_active[c] = slot_cfg[c];
            p_alive[c]  = (slot_cfg[c] != SLOT_OFF) ? 1 : 0;
        }
        p_subx[c] = 0;
        p_suby[c] = 0;
        p_px[c] = sx;
        p_py[c] = sy;
        p_vx[c] = 0;
        p_vy[c] = 0;
        p_facing[c] = (sx < 128) ? 0 : 1;
        p_aim[c] = p_facing[c] ? DIR_W : DIR_E;
        p_ground[c] = 0;
        p_wall[c] = 0;
        p_coyote[c] = 0;
        p_jbuf[c] = 0;
        p_drop[c] = 0;
        p_draw[c] = 0;
        p_aim_lock[c] = 0;
        p_catch[c] = 0;
        p_ammo[c] = (variant_mode == VAR_ONESHOT) ? 1 : MAX_AMMO;
        p_anim[c] = 0;
        p_invuln[c] = 30;
        p_aitmr[c] = 0;
        p_aipad[c] = 0;
        p_shield[c] = (variant_mode == VAR_SHIELD) ? 1 : 0;
        p_wings[c] = (variant_mode == VAR_WINGS) ? 1 : 0;
        p_airjump[c] = 1;
        if (variant_mode == VAR_BOMBS) {
            p_arrtype[c] = ARR_BOMB;
            p_spec_cnt[c] = MAX_AMMO;
        } else {
            p_arrtype[c] = ARR_NORMAL;
            p_spec_cnt[c] = 0;
        }
        p_dash[c] = 0;
        p_dash_cd[c] = 0;
        p_tap_dir[c] = 0;
        p_tap_tmr[c] = 0;
        p_duck[c] = 0;
        p_cloak[c] = 0;
        p_portal_cd[c] = 0;
    }

    /* Clear arrows, brambles, ghosts & particles */
    for (c = 0; c < MAX_ARROWS; c++) {
        a_state[c] = ARROW_FREE;
        a_kind[c] = ARR_NORMAL;
        a_bounce[c] = 0;
    }
    for (c = 0; c < MAX_BRAMBLES; c++) br_tmr[c] = 0;
    br_active_cnt = 0;
    for (c = 0; c < MAX_GHOSTS; c++) gh_active[c] = 0;
    for (c = 0; c < MAX_PARTICLES; c++) pt_tmr[c] = 0;
    for (c = 0; c < MAX_PUFFS; c++) { puff_tmr[c] = 0; puff_pal[c] = 0; }
    pup_msg_tmr = 0;

    /* Spawn initial TowerFall powerups on arena pedestals (inactive in Trials/Range) */
    for (c = 0; c < MAX_PUPS; c++) {
        pup_x[c] = pup_coords[idx][c][0] << 3;
        pup_y[c] = (pup_coords[idx][c][1] << 3) + ARENA_Y_TOP;
        pup_type[c] = (game_mode == MODE_TRIALS || game_mode == MODE_RANGE) ? PUP_NONE : (unsigned char)(((idx + round_num + c) & 7) + 1);
        pup_tmr[c] = 0;
    }

    /* Initialize Trials or Shooting Range targets */
    trials_rem = 0;
    trials_sec = 0;
    trials_sub = 0;
    if (game_mode == MODE_TRIALS) {
        tr_alive[0] = 1; tr_x[0] = (spawn_coords[idx][1][0] << 3) + 4; tr_y[0] = (spawn_coords[idx][1][1] << 3) + ARENA_Y_TOP + 4;
        tr_alive[1] = 1; tr_x[1] = (spawn_coords[idx][2][0] << 3) + 4; tr_y[1] = (spawn_coords[idx][2][1] << 3) + ARENA_Y_TOP + 4;
        tr_alive[2] = 1; tr_x[2] = (spawn_coords[idx][3][0] << 3) + 4; tr_y[2] = (spawn_coords[idx][3][1] << 3) + ARENA_Y_TOP + 4;
        tr_alive[3] = 1; tr_x[3] = (pup_coords[idx][0][0] << 3) + 4;   tr_y[3] = (pup_coords[idx][0][1] << 3) + ARENA_Y_TOP + 4;
        tr_alive[4] = 1; tr_x[4] = (pup_coords[idx][1][0] << 3) + 4;   tr_y[4] = (pup_coords[idx][1][1] << 3) + ARENA_Y_TOP + 4;
        tr_alive[5] = 1; tr_x[5] = 128; tr_y[5] = ARENA_Y_TOP + 100;
        for (r = 10; r < 22; r++) {
            if (arena_map[(r << 5) + 16] == COL_EMPTY) {
                tr_y[5] = (r << 3) + ARENA_Y_TOP + 4;
                break;
            }
        }
        trials_rem = MAX_TARGETS;
    } else if (game_mode == MODE_RANGE) {
        static const unsigned char r_tx[MAX_TARGETS] = { 128, 216, 180, 176,  72, 224 };
        static const unsigned char r_ty[MAX_TARGETS] = {  42,  84, 140, 166, 140, 214 };
        static const unsigned char r_cc[4] = { 10, 10, 21, 21 };
        static const unsigned char r_cr[4] = { 14, 15, 14, 15 };
        for (c = 0; c < MAX_TARGETS; c++) {
            tr_alive[c] = 1;
            tr_x[c] = r_tx[c];
            tr_y[c] = r_ty[c];
        }
        /* Stamp 4 destructible cracked blocks for Bomb / Prism arrow testing */
        for (c = 0; c < 4; c++) {
            arena_map[((unsigned int)r_cr[c] << 5) + r_cc[c]] = COL_CRACKED;
            vram_adr(NTADR_A(r_cc[c], (unsigned char)(r_cr[c] + ARENA_ROW_OFF)));
            vram_put(TILE_CRACKED);
        }
        trials_rem = MAX_TARGETS;
    } else {
        for (c = 0; c < MAX_TARGETS; c++) tr_alive[c] = 0;
    }

    /* Setup data-driven moving hazards (disabled in Shooting Range) */
    for (c = 0; c < MAX_HAZARDS; c++) {
        if (game_mode != MODE_RANGE && c < hazard_cnt[idx]) {
            h_active[c] = 1;
            h_x[c]    = hazard_init_x[idx][c];
            h_y[c]    = hazard_init_y[idx][c];
            h_vx[c]   = hazard_init_vx[idx][c];
            h_vy[c]   = hazard_init_vy[idx][c];
            h_minx[c] = hazard_init_minx[idx][c];
            h_maxx[c] = hazard_init_maxx[idx][c];
            h_miny[c] = hazard_init_miny[idx][c];
            h_maxy[c] = hazard_init_maxy[idx][c];
        } else {
            h_active[c] = 0;
        }
    }
}

void restore_banner_area_b3(unsigned char idx) {
    const char * const *rows;
    unsigned char sr, c, t;
    unsigned char *nt_row = ar_nt_row;

    if (idx >= ARENA_COUNT) idx = 0;
    arena_chr0_cur = arena_chr0_tbl[idx];
    if (arena_chr0_cur) {
        MMC1_SET_CHR0(arena_chr0_cur);
        pal_bg(arena_pal_tbl[idx]);
    }
    rows = all_arenas[idx];
    arena_has_spikes = arena_has_spikes_tbl[idx];

    /* Banner covers nametable rows 12..16, cols 4..27 (arena rows 9..13) */
    for (sr = 12; sr <= 16; sr++) {
        unsigned char ar = sr - ARENA_ROW_OFF;
        unsigned int off = (unsigned int)ar << 5;
        for (c = 0; c < 24; c++) {
            if (arena_bg_cnt[idx] > 0) {
                t = arena_nt_buf[off + c + 4];
                if (rows[ar][c + 4] == '*' && arena_map[off + c + 4] == COL_EMPTY) {
                    t = TILE_EMPTY;
                }
            } else {
                unsigned char col;
                char_to_tile_col(rows[ar][c + 4], &t, &col);
                if (col == COL_CRACKED && arena_map[off + c + 4] == COL_EMPTY) {
                    t = TILE_EMPTY;
                }
            }
            nt_row[c] = t;
        }
        vram_adr(NTADR_A(4, sr));
        vram_write(nt_row, 24);
    }
}

static const unsigned char ar_q_mask[4] = { 0x03, 0x0C, 0x30, 0xC0 };
static const unsigned char ar_q_val[16] = {
    0x00, 0x00, 0x00, 0x00,
    0x01, 0x04, 0x10, 0x40,
    0x02, 0x08, 0x20, 0x80,
    0x03, 0x0C, 0x30, 0xC0
};

/* Attribute-safe scenic stamp writer into arena_nt_buf ($6400) and ar_attr_ptr[64].
   Never overwrites foreground tiles and never clobbers a conflicting 2x2 attr block. */
static void arena_bg_put_b3(unsigned char r, unsigned char c, unsigned char tile) {
    unsigned int off;
    unsigned char sr, aidx, q, want, r0, c0, dr, dc;
    unsigned char *ap;
    if (r >= ARENA_ROWS || c >= ARENA_COLS) return;
    off = ((unsigned int)r << 5) + c;
    if (arena_nt_buf[off] != TILE_EMPTY) return;

    sr = (unsigned char)(r + ARENA_ROW_OFF);
    aidx = (unsigned char)(((sr >> 2) << 3) | (c >> 2));
    q = (unsigned char)((sr & 2) | ((c & 2) >> 1));
    ap = ar_attr_ptr + aidx;
    want = ar_q_val[(ar_st_pal << 2) | q];
    if ((*ap & ar_q_mask[q]) != want) {
        r0 = (sr & 1) ? (unsigned char)(r - 1) : r;
        c0 = (unsigned char)(c & 0xFE);
        for (dr = 0; dr < 2; dr++) {
            unsigned char rr = (unsigned char)(r0 + dr);
            if (rr >= ARENA_ROWS) continue;
            for (dc = 0; dc < 2; dc++) {
                unsigned char cc = (unsigned char)(c0 + dc);
                if (cc >= ARENA_COLS) continue;
                if (arena_nt_buf[((unsigned int)rr << 5) + cc] != TILE_EMPTY) return;
            }
        }
        *ap = (unsigned char)((*ap & ~(unsigned int)ar_q_mask[q]) | want);
    }
    arena_nt_buf[off] = tile;
}

static void arena_bg_rect_b3(unsigned char r0, unsigned char c0,
                             unsigned char tw, unsigned char th, unsigned char base_t) {
    unsigned char dr, dc, t = base_t;
    for (dr = 0; dr < th; dr++) {
        for (dc = 0; dc < tw; dc++) {
            arena_bg_put_b3((unsigned char)(r0 + dr), (unsigned char)(c0 + dc), t++);
        }
    }
}

#include "fuji_map.h"

static void arena_apply_stamp_b3(unsigned char sid, unsigned char c0, unsigned char r0, unsigned char pal) {
    unsigned char dr, dc, t;
    if (sid == 0xFF) { /* Custom grouped element cell: c0=(col|(pal<<5)|(fg<<7)), r0=row, pal=tidx */
        unsigned char cc = c0 & 31;
        ar_st_pal = (c0 >> 5) & 3;
        if (c0 & 0x80) {
            if (r0 < ARENA_ROWS && cc < ARENA_COLS) {
                unsigned char sr = (unsigned char)(r0 + ARENA_ROW_OFF);
                unsigned char aidx = ((sr >> 2) << 3) | (cc >> 2);
                unsigned char shift = ((sr & 2) << 1) | (cc & 2);
                arena_nt_buf[((unsigned int)r0 << 5) | cc] = pal;
                ar_attr_ptr[aidx] = (ar_attr_ptr[aidx] & ~(3 << shift)) | (ar_st_pal << shift);
            }
        } else {
            arena_bg_put_b3(r0, cc, pal);
        }
        return;
    }
    ar_st_pal = pal;
    if (sid == 0) { /* Giant 22x10 Mt. Fuji / Erupting Volcano */
        for (dr = 0; dr < FUJI_TH; dr++) {
            for (dc = 0; dc < FUJI_TW; dc++) {
                t = fuji_maps[(arena_chr0_cur == 15) ? 1 :
                              ((arena_chr0_cur == 16 || arena_chr0_cur == 17) ? 2 :
                               ((arena_chr0_cur == 18) ? 3 : 0))][dr][dc];
                if (t) arena_bg_put_b3((unsigned char)(r0 + dr), (unsigned char)(c0 + dc), t);
            }
        }
    } else if (sid == 1) { /* pagoda: 4x5 masked */
        t = 0xAF;
        arena_bg_put_b3(r0, (unsigned char)(c0 + 1), t++);
        arena_bg_put_b3(r0, (unsigned char)(c0 + 2), t++);
        for (dr = 1; dr < 5; dr++)
            for (dc = 0; dc < 4; dc++)
                arena_bg_put_b3((unsigned char)(r0 + dr), (unsigned char)(c0 + dc), t++);
    } else if (sid == 2) { /* shrine: 6x3 */
        arena_bg_rect_b3(r0, c0, 6, 3, 0xC1);
    } else if (sid == 3) { /* tree: 4x4 masked */
        t = 0xD3;
        for (dr = 0; dr < 3; dr++)
            for (dc = 0; dc < 4; dc++)
                arena_bg_put_b3((unsigned char)(r0 + dr), (unsigned char)(c0 + dc), t++);
        arena_bg_put_b3((unsigned char)(r0 + 3), (unsigned char)(c0 + 1), t++);
        arena_bg_put_b3((unsigned char)(r0 + 3), (unsigned char)(c0 + 2), t++);
    } else if (sid == 4) { /* mountains: 6x2 */
        arena_bg_rect_b3(r0, c0, 6, 2, 0xE1);
    } else if (sid == 5) { /* cloud_lg: 4x2 (parallax) */
        arena_bg_rect_b3(r0, c0, 4, 2, 0xED);
    } else if (sid == 6) { /* cloud_sm: 2x1 (parallax) */
        arena_bg_put_b3(r0, c0, 0x8C);
        arena_bg_put_b3(r0, (unsigned char)(c0 + 1), 0x8D);
    } else if (sid == 7) { /* village: 3x2 */
        arena_bg_rect_b3(r0, c0, 3, 2, 0xF5);
    } else if (sid == 8) { /* bonsai: 2x2 */
        arena_bg_rect_b3(r0, c0, 2, 2, 0xFB);
    } else if (sid == 9) { /* lantern_tall: 1x2 */
        arena_bg_put_b3(r0, c0, 0x7B);
        arena_bg_put_b3((unsigned char)(r0 + 1), c0, 0x7C);
    } else if (sid == 10) { /* fence: 2x1 */
        arena_bg_put_b3(r0, c0, 0x7D);
        arena_bg_put_b3(r0, (unsigned char)(c0 + 1), 0x7E);
    } else if (sid == 11) { /* mist: 2x1 (parallax) */
        arena_bg_put_b3(r0, c0, 0x90);
        arena_bg_put_b3(r0, (unsigned char)(c0 + 1), 0x90);
    } else if (sid == 12) { /* wisps: 2x2 (parallax) */
        arena_bg_put_b3(r0, c0, 0x8E);
        arena_bg_put_b3((unsigned char)(r0 + 1), (unsigned char)(c0 + 1), 0x8F);
    }
}

/* 6-frame death smoke puff (puff_quad_b3 in BANK3 asm) */

static const unsigned char tele_f3_up[10]  = { 64, 56, 48, 40, 32, 24, 16, 16,  8,  8 };
static const unsigned char tele_f3_out[10] = {  0,  0,  0,  0,  0,  0,  1,  0,  1,  0 };
static const unsigned char tele_f4_up[18]  = {
    56,
    48, 48, 48,
    40, 40,
    32, 32, 32,
    24, 24, 24,
    16, 16, 16,
     8,  8,  8
};
static const signed char tele_f4_dx[18] = {
    -4,
    -12, -4, 4,
    -12,  4,
    -12, -4, 4,
    -12, -4, 4,
    -12, -4, 4,
    -12, -4, 4
};
static const signed char tele_f5_dx[7]   = { -8, -1,  5, -1,  5, -10,  3 };
static const unsigned char tele_f5_up[7] = { 38, 33, 22, 47, 45,  12, 10 };

static void teleport_oam_b3(unsigned char f) {
    unsigned char cx, ybot, ymin, k, up, ty, lx, rx, st;

    cx = (unsigned char)(p_px[0] + 6);
    ybot = (unsigned char)(p_py[0] + PLR_H);
    if (cx < 16) cx = 16;
    else if (cx > 240) cx = 240;
    if (ybot < 32) ybot = 32;
    else if (ybot > 224) ybot = 224;
    ymin = (adv.rows > 26) ? 8 : ARENA_Y_TOP;

    if (f == 0) {
        if (ybot >= (unsigned char)(ymin + 8) && spr_idx < 248) {
            ty = (unsigned char)(ybot - 8);
            zp_st = SPR_TELE_F0;
            zp_sy = ty; zp_sx = (unsigned char)(cx - 8); zp_sa = 1;              fast_spr();
            zp_sy = ty; zp_sx = cx;                      zp_sa = 1 | OAM_FLIP_H; fast_spr();
        }
    } else if (f == 1) {
        for (k = 0; k < 5; k++) {
            up = (unsigned char)(40 - (k << 3));
            if (ybot < (unsigned char)(ymin + up) || spr_idx >= 248) continue;
            ty = (unsigned char)(ybot - up);
            zp_st = (unsigned char)(SPR_TELE_F1 + k);
            zp_sy = ty; zp_sx = (unsigned char)(cx - 8); zp_sa = 1;              fast_spr();
            zp_sy = ty; zp_sx = cx;                      zp_sa = 1 | OAM_FLIP_H; fast_spr();
        }
    } else if (f == 2) {
        /* 32x16 blazing base splash */
        for (k = 0; k < 2; k++) {
            up = (unsigned char)(16 - (k << 3));
            if (ybot < (unsigned char)(ymin + up) || spr_idx >= 240) continue;
            ty = (unsigned char)(ybot - up);
            st = (unsigned char)(SPR_TELE_F2_BASE + (k << 1));
            zp_sy = ty; zp_st = st;     zp_sx = (unsigned char)(cx - 16); zp_sa = 1;              fast_spr();
            zp_sy = ty; zp_st = st + 1; zp_sx = (unsigned char)(cx - 8);  zp_sa = 1;              fast_spr();
            zp_sy = ty; zp_st = st + 1; zp_sx = cx;                       zp_sa = 1 | OAM_FLIP_H; fast_spr();
            zp_sy = ty; zp_st = st;     zp_sx = (unsigned char)(cx + 8);  zp_sa = 1 | OAM_FLIP_H; fast_spr();
        }
        /* Repeating 16px-wide energy pillar shooting straight up to top of screen */
        if (ybot >= (unsigned char)(ymin + 24)) {
            ty = (unsigned char)(ybot - 24);
            st = 1;
            while (spr_idx < 248) {
                zp_st = (unsigned char)(SPR_TELE_F2_SHFT + st);
                zp_sy = ty; zp_sx = (unsigned char)(cx - 8); zp_sa = 1;              fast_spr();
                zp_sy = ty; zp_sx = cx;                      zp_sa = 1 | OAM_FLIP_H; fast_spr();
                if (ty < (unsigned char)(ymin + 8)) break;
                ty = (unsigned char)(ty - 8);
                st ^= 1;
            }
        }
    } else if (f == 3) {
        for (k = 0; k < 10; k++) {
            up = tele_f3_up[k];
            if (ybot < (unsigned char)(ymin + up) || spr_idx >= 248) continue;
            ty = (unsigned char)(ybot - up);
            lx = tele_f3_out[k] ? (unsigned char)(cx - 16) : (unsigned char)(cx - 8);
            rx = tele_f3_out[k] ? (unsigned char)(cx + 8)  : cx;
            zp_st = (unsigned char)(SPR_TELE_F3 + k);
            zp_sy = ty; zp_sx = lx; zp_sa = 1;              fast_spr();
            zp_sy = ty; zp_sx = rx; zp_sa = 1 | OAM_FLIP_H; fast_spr();
        }
    } else if (f == 4) {
        for (k = 0; k < 18; k++) {
            up = tele_f4_up[k];
            if (ybot < (unsigned char)(ymin + up) || spr_idx >= 252) continue;
            zp_sy = (unsigned char)(ybot - up);
            zp_sx = (unsigned char)((signed char)cx + tele_f4_dx[k]);
            zp_st = (k < 15) ? (unsigned char)(SPR_TELE_F4_A + k) : (unsigned char)(SPR_TELE_F4_B + k - 15);
            zp_sa = 1;
            fast_spr();
        }
    } else {
        for (k = 0; k < 7; k++) {
            up = tele_f5_up[k];
            if (ybot < (unsigned char)(ymin + up) || spr_idx >= 252) continue;
            zp_sy = (unsigned char)(ybot - up);
            zp_sx = (unsigned char)((signed char)cx + tele_f5_dx[k]);
            zp_st = (k < 3) ? SPR_TELE_STAR_L : SPR_TELE_STAR_S;
            zp_sa = 1;
            fast_spr();
        }
    }
}

/* Custom tileset 45-degree diagonal slopes (0xB0..0xB7 '/', 0xB8..0xBF '\')
   and climbable ladders (0xC0..0xC7) for Multiplayer / Trials / Range arenas. */
static void mp_custom_slope_ladder_b3(void) {
    unsigned char i, cx, col, row, t, t2, fy, wy;
    for (i = 0; i < MAX_PLAYERS; i++) {
        if (!p_alive[i]) continue;
        cx = (unsigned char)(p_px[i] + (PLR_W >> 1));
        col = cx >> 3;
        fy = (unsigned char)(p_py[i] + PLR_H);
        if (p_vy[i] >= 0 && fy >= ARENA_Y_TOP && fy < 232 && adv_rbounds[2] < adv_rbounds[4]) {
            row = (unsigned char)((fy - ARENA_Y_TOP) >> 3);
            if (row < ARENA_ROWS) {
                t = arena_nt_buf[((unsigned int)row << 5) | col];
                if ((t < adv_rbounds[2] || t >= adv_rbounds[4]) && row > 0) {
                    t2 = arena_nt_buf[((unsigned int)(row - 1) << 5) | col];
                    if (t2 >= adv_rbounds[2] && t2 < adv_rbounds[4]) { row--; t = t2; }
                }
                if (t >= adv_rbounds[2] && t < adv_rbounds[4]) {
                    wy = (unsigned char)(ARENA_Y_TOP + (row << 3) +
                         ((t < adv_rbounds[3]) ? (unsigned char)(7 - (cx & 7)) : (cx & 7)));
                    if ((unsigned char)(fy + 3) >= wy) {
                        p_py[i] = (unsigned char)(wy - PLR_H);
                        p_suby[i] = 0; p_vy[i] = 0; p_ground[i] = 1;
                    }
                }
            }
        }
        if (!(pad_trig[i] & PAD_A) && (unsigned char)(p_py[i] + 7) >= ARENA_Y_TOP && fy < 232 && adv_rbounds[4] < adv_rbounds[5]) {
            row = (unsigned char)((p_py[i] + 7 - ARENA_Y_TOP) >> 3);
            t = (row < ARENA_ROWS) ? arena_nt_buf[((unsigned int)row << 5) | col] : 0;
            row = (unsigned char)((fy - ARENA_Y_TOP) >> 3);
            t2 = (row < ARENA_ROWS) ? arena_nt_buf[((unsigned int)row << 5) | col] : 0;
            if ((t >= adv_rbounds[4] && t < adv_rbounds[5]) || (t2 >= adv_rbounds[4] && t2 < adv_rbounds[5])) {
                if (pad_cur[i] & PAD_UP) {
                    if (p_py[i] > ARENA_Y_TOP + 2) {
                        row = (unsigned char)((p_py[i] - 2 - ARENA_Y_TOP) >> 3);
                        if (arena_map[((unsigned int)row << 5) | col] < COL_SOLID) p_py[i] -= 2;
                    }
                    p_vy[i] = 0; p_ground[i] = 1;
                } else if (pad_cur[i] & PAD_DOWN) {
                    row = (unsigned char)((fy + 2 - ARENA_Y_TOP) >> 3);
                    if (row < ARENA_ROWS && arena_map[((unsigned int)row << 5) | col] < COL_SOLID) {
                        p_py[i] += 2; p_drop[i] = 4;
                    }
                    p_vy[i] = 0; p_ground[i] = 1;
                } else if (p_vy[i] > 0 && !p_ground[i]) {
                    p_vy[i] = 0; p_ground[i] = 1;
                }
            }
        }
    }
}

void smoke_step_oam_b3(void) {
    unsigned char i, raw, rem, f, cx, cy, base, cnt, k, pal;
    unsigned char lx, rx, ty, by, t;

    if (game_state == STATE_PLAY) {
        if (game_mode != MODE_ADVENTURE) {
            if (arena_chr0_cur >= 48) mp_custom_slope_ladder_b3();
            if (game_mode == MODE_RANGE) {
                /* Render all 5 permanent arrow upgrade pedestals staggered across floor + low bridges (<=3/scanline) */
                static const unsigned char r_px[5] = { 44, 76, 124, 172, 188 };
                static const unsigned char r_py[5] = { 212, 188, 212, 188, 212 };
                static const unsigned char r_pt[5] = {
                    SPR_BOMB_V0, SPR_BOLT_V, SPR_PRISM_V, SPR_DRILL_V, 0x6C
                };
                static const unsigned char r_pp[5] = { 0, 3, 1, 3, 2 };
                i = (frame_cnt & 8) ? 1 : 0;
                for (k = 0; k < 5; k++) {
                    if (spr_idx < 248) {
                        unsigned char sy = (unsigned char)(r_py[k] - i);
                        zp_sx = r_px[k];
                        zp_sy = sy;
                        zp_st = SPR_ARR_TAIL_V;
                        zp_sa = r_pp[k];
                        fast_spr();
                        zp_sy = (unsigned char)(sy - 8);
                        zp_st = (unsigned char)(r_pt[k] | ((k == 0) ? i : 0));
                        fast_spr();
                    }
                    /* Highlight currently equipped arrow upgrade with a pulsing aim marker above it */
                    if (p_arrtype[0] == (unsigned char)(k + 1) && (frame_cnt & 4) && spr_idx < 252) {
                        zp_sx = r_px[k];
                        zp_sy = (unsigned char)(r_py[k] - 18);
                        zp_st = SPR_AIM_DOT;
                        zp_sa = r_pp[k];
                        fast_spr();
                    }
                }
            }
            if (zp_tmp) fast_spec_arrows_b3();
            fast_puffs_oam_b3();
            return;
        }
        if (adv.clear == 2) {
            raw = puff_tmr[0];
            if (raw == 0) return;
            if (raw > 30)      f = 0;
            else if (raw > 24) f = 1;
            else if (raw > 18) f = 2;
            else if (raw > 12) f = 3;
            else if (raw > 6)  f = 4;
            else               f = 5;
            puff_tmr[0] = (unsigned char)(raw - 1);
            mmc1_set_chr1(20);
            teleport_oam_b3(f);
            return;
        }
        if (zp_tmp && !adv.boss_lock) fast_spec_arrows_b3();
        fast_puffs_oam_b3();
        return;
    }

    if (game_state == STATE_PAUSED) return;
    if (game_state == STATE_ROUND_IN || game_state == STATE_TITLE ||
        game_state == STATE_MENU || game_state == STATE_SPLASH ||
        game_mode == MODE_ADVENTURE) {
        puff_tmr[0] = 0; puff_tmr[1] = 0; puff_tmr[2] = 0; puff_tmr[3] = 0;
        return;
    }
    if (zp_tmp) fast_spec_arrows_b3();
    fast_puffs_oam_b3();
    (void)i; (void)rem; (void)cx; (void)cy; (void)base; (void)cnt; (void)k; (void)pal;
    (void)lx; (void)rx; (void)ty; (void)by; (void)t;
}

/* ==========================================================================
   Title Screen Animated 3-Variant Lightning Engine (BANK3; art draw in BANK12)
   Uses WRAM $6000..$6007 (idle on title) + ZP temps -> 0 BSS bytes!
   ========================================================================== */
#define TITLE_BOLTS_ONLY
#include "title_screen_data.h"

#define TL_TMR  arena_map[0]
#define TL_WAIT arena_map[1]
#define TL_BOLT arena_map[2]
#define TL_X    arena_map[3]
#define TL_FLIP arena_map[4]
#define TL_LAST arena_map[5]

static const unsigned char title_bolt_xs[6] = { 8, 192, 24, 204, 16, 180 };

void step_title_lightning_b3(void) {
    if (!TL_TMR) {
        if (TL_WAIT) {
            TL_WAIT--;
        } else {
            zp_i = rand8();
            TL_BOLT = (unsigned char)(TL_BOLT + 1 + (zp_i & 1));
            if (TL_BOLT >= 3) TL_BOLT = (unsigned char)(TL_BOLT - 3);
            zp_tmp = (unsigned char)(TL_LAST + 1 + ((zp_i >> 2) & 3));
            while (zp_tmp >= 6) zp_tmp = (unsigned char)(zp_tmp - 6);
            TL_LAST = zp_tmp;
            TL_X = title_bolt_xs[zp_tmp];
            TL_FLIP = (zp_tmp & 1) ? OAM_FLIP_H : 0;
            TL_TMR = 18;
        }
        oam_hide_rest(spr_idx);
        return;
    }

    if (TL_TMR >= 15) {
        zp_i = 0; zp_tmp = 0x0C;
    } else if (TL_TMR >= 11) {
        zp_i = 1; zp_tmp = (TL_TMR <= 12) ? 0x11 : 0x0C;
    } else if (TL_TMR >= 5) {
        zp_i = 2; zp_tmp = (TL_TMR >= 8 || TL_TMR == 6) ? 0x2C : 0x11;
    } else {
        zp_i = 3; zp_tmp = 0x0C;
    }
    pal_col(9, zp_tmp);
    pal_col(13, zp_tmp);

    zp_sx = (unsigned char)(TITLE_BOLT_R4_BASE + (TL_BOLT << 1));
    *(volatile unsigned char *)0x8000 = 4;
    *(volatile unsigned char *)0x8001 = zp_sx;
    *(volatile unsigned char *)0x8000 = 5;
    *(volatile unsigned char *)0x8001 = (unsigned char)(zp_sx + 1);

    zp_sy = (unsigned char)((TL_BOLT << 2) | zp_i);
    *(unsigned int *)(arena_map + 6) = title_bolt_off[zp_sy];
    zp_px = title_bolt_cnt[zp_sy];
    zp_st = title_bolt_tile0[zp_sy];
    zp_sa = (unsigned char)(OAM_BEHIND | 3 | TL_FLIP);

    while (zp_px--) {
        if (spr_idx >= 248) break;
        zp_py = title_bolt_xy[(*(unsigned int *)(arena_map + 6))++];
        zp_sx = (unsigned char)(zp_py & 0x0F);
        zp_sy = (unsigned char)(zp_py >> 4);
        OAM_BUF[spr_idx + 0] = (unsigned char)(zp_sy << 3);
        OAM_BUF[spr_idx + 1] = zp_st++;
        OAM_BUF[spr_idx + 2] = zp_sa;
        OAM_BUF[spr_idx + 3] = (unsigned char)(TL_X + ((TL_FLIP ? (unsigned char)(5 - zp_sx) : zp_sx) << 3));
        spr_idx = (unsigned char)(spr_idx + 4);
    }
    oam_hide_rest(spr_idx);

    TL_TMR--;
    if (!TL_TMR) {
        pal_col(9, 0x0C);
        pal_col(13, 0x0C);
        zp_i = rand8();
        TL_WAIT = ((zp_i & 7) == 0) ? 16 : (unsigned char)(52 + (zp_i & 63));
    }
}
