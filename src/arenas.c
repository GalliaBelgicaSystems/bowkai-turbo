#include "game.h"
#include "arenas_content.h"

const char *arena_name_b0(unsigned char idx) {
    if (idx >= ARENA_COUNT) idx = 0;
    return arena_names[idx];
}

const char *arena_menu_label_b0(unsigned char idx) {
    if (idx >= ARENA_COUNT) return "CYCLE ALL   ";
    return arena_menu_labels[idx];
}

static void char_to_tile_col(char ch, unsigned char *tile, unsigned char *col) {
    switch (ch) {
        case '#': *tile = TILE_STONE_TOP; *col = COL_SOLID;  break;
        case '%': *tile = TILE_STONE;     *col = COL_SOLID;  break;
        case '=': *tile = TILE_WOOD;      *col = COL_SOLID;  break;
        case '|': *tile = TILE_PILLAR;    *col = COL_SOLID;  break;
        case '-': *tile = TILE_BRIDGE;    *col = COL_ONEWAY; break;
        case '^': *tile = TILE_SPIKE_UP;  *col = COL_SPIKE;  break;
        case 'v': *tile = TILE_SPIKE_DN;  *col = COL_SPIKE;  break;
        case 'L': *tile = TILE_LANTERN;   *col = COL_EMPTY;  break;
        case 'B': *tile = TILE_BAMBOO;    *col = COL_EMPTY;  break;
        case 'F': *tile = TILE_BAMBOO_LF; *col = COL_EMPTY;  break;
        case 'W': *tile = TILE_SHOJI;     *col = COL_EMPTY;  break;
        case 'T': *tile = TILE_TORII_L;   *col = COL_EMPTY;  break;
        case 'M': *tile = TILE_TORII_M;   *col = COL_EMPTY;  break;
        case 'R': *tile = TILE_TORII_R;   *col = COL_EMPTY;  break;
        case 'P': *tile = TILE_TORII_P;   *col = COL_EMPTY;  break;
        case '/': *tile = TILE_ROOF_L;    *col = COL_EMPTY;  break;
        case '\\':*tile = TILE_ROOF_R;    *col = COL_EMPTY;  break;
        case 'A': *tile = TILE_MOUNT;     *col = COL_EMPTY;  break;
        default:  *tile = TILE_EMPTY;     *col = COL_EMPTY;  break;
    }
}

static unsigned char tile_pal(unsigned char t) {
    if (t == TILE_STONE_TOP || t == TILE_STONE || t == TILE_BAMBOO || t == TILE_BAMBOO_LF || t == TILE_MOUNT)
        return 1; /* Jade / Stone / Bamboo */
    if (t == TILE_SPIKE_UP || t == TILE_SPIKE_DN || t == TILE_PILLAR)
        return 2; /* Steel / Spikes */
    if (t == TILE_STAR_FULL || t == TILE_AMMO_FULL)
        return 3; /* Gold */
    return 0;     /* Wood / Torii / Lantern / Bridge */
}

void load_arena_b0(unsigned char idx) {
    const char * const *rows;
    unsigned char r, c, t, col;
    unsigned char nt_row[32];
    unsigned char attr[64];
    unsigned int off;

    if (idx >= ARENA_COUNT) idx = 0;
    rows = all_arenas[idx];
    arena_has_spikes = arena_has_spikes_tbl[idx];

    /* Clear attribute table */
    for (c = 0; c < 64; c++) attr[c] = 0;

    /* Populate arena_map in WRAM ($6000) and stream nametable rows 3..28 */
    for (r = 0; r < ARENA_ROWS; r++) {
        off = (unsigned int)r << 5;
        for (c = 0; c < ARENA_COLS; c++) {
            char_to_tile_col(rows[r][c], &t, &col);
            arena_map[off + c] = col;
            nt_row[c] = t;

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
        vram_adr(NTADR_A(0, r + ARENA_ROW_OFF));
        vram_write(nt_row, 32);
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
        p_active[c] = slot_cfg[c];
        p_alive[c] = (slot_cfg[c] != SLOT_OFF) ? 1 : 0;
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
        p_catch[c] = 0;
        p_ammo[c] = MAX_AMMO;
        p_anim[c] = 0;
        p_invuln[c] = 30;
        p_aitmr[c] = 0;
        p_aipad[c] = 0;
        p_shield[c] = 0;
        p_wings[c] = 0;
        p_airjump[c] = 1;
        p_arrtype[c] = ARR_NORMAL;
        p_spec_cnt[c] = 0;
        p_dash[c] = 0;
        p_dash_cd[c] = 0;
        p_tap_dir[c] = 0;
        p_tap_tmr[c] = 0;
    }

    /* Clear arrows & particles */
    for (c = 0; c < MAX_ARROWS; c++) {
        a_state[c] = ARROW_FREE;
        a_kind[c] = ARR_NORMAL;
    }
    for (c = 0; c < MAX_PARTICLES; c++) pt_tmr[c] = 0;

    /* Spawn initial TowerFall powerups on arena pedestals */
    for (c = 0; c < MAX_PUPS; c++) {
        pup_x[c] = pup_coords[idx][c][0] << 3;
        pup_y[c] = (pup_coords[idx][c][1] << 3) + ARENA_Y_TOP;
        pup_type[c] = (unsigned char)(((idx + round_num + c) & 3) + 1);
        pup_tmr[c] = 0;
    }

    /* Setup data-driven moving hazards */
    for (c = 0; c < MAX_HAZARDS; c++) {
        if (c < hazard_cnt[idx]) {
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

void restore_banner_area_b0(unsigned char idx) {
    const char * const *rows;
    unsigned char sr, c, t, col;
    unsigned char nt_row[24];

    if (idx >= ARENA_COUNT) idx = 0;
    rows = all_arenas[idx];
    arena_has_spikes = arena_has_spikes_tbl[idx];

    /* Banner covers nametable rows 12..16, cols 4..27 (arena rows 9..13) */
    for (sr = 12; sr <= 16; sr++) {
        unsigned char ar = sr - ARENA_ROW_OFF;
        for (c = 0; c < 24; c++) {
            char_to_tile_col(rows[ar][c + 4], &t, &col);
            nt_row[c] = t;
        }
        vram_adr(NTADR_A(4, sr));
        vram_write(nt_row, 24);
    }
}
