#include "game.h"

/*
 * 6 Japanese-inspired NES Arenas (32 cols x 26 rows, nametable rows 3..28)
 * Designed with strict 2x2 NES attribute-block alignment (zero color clash),
 * solid stone/timber architecture, and symmetrical TowerFall combat geometry.
 *
 * Legend:
 *   . = empty             # = mossy turf top (solid, P1)   % = stone brick (solid, P1)
 *   = = timber beam (solid, P0)   - = one-way bridge (P0)  | = riveted panel (solid, P2)
 *   ^ = floor spike (P2)  v = ceiling spike (P2)           L = wall torch (deco, P0)
 *   B = sapling (deco, P1)        F = grass bush (deco, P1) W = arched window (deco, P0)
 *   T/M/R/P = torii gate (P0)     / \ = pagoda roof (P0)   A = mountain (deco, P1)
 */

static const char * const arena_dojo[ARENA_ROWS] = {
    "================================", /* 0  (row 3) solid timber ceiling */
    "=..L........................L..=", /* 1 */
    "=..............................=", /* 2 */
    "=...........--------...........=", /* 3  high center bridge */
    "=..F........................F..=", /* 4  dojo garden bushes */
    "=.######......./\\.......######.=", /* 5  upper mossy turf wings + pagoda gable */
    "=.%%%%%%....TMMMMMMR....%%%%%%.=", /* 6  center pagoda sanctuary */
    "=...........P......P...........=", /* 7 */
    "=..L........W.L..L.W........L..=", /* 8 */
    "=..----.....========.....----..=", /* 9  sanctuary floor & wing bridges */
    "=..............................=", /* 10 */
    "=..............................=", /* 11 */
    "=..W........--------........W..=", /* 12 arched windows & mid bridge */
    "======....................======", /* 13 side timber balconies */
    "=..............................=", /* 14 */
    "=..L........................L..=", /* 15 */
    "=..----..................----..=", /* 16 lower wing bridges */
    "=...........########...........=", /* 17 center stone plinth */
    "=...........%%%%%%%%...........=", /* 18 */
    "=.######................######.=", /* 19 lower turf terraces */
    "=.%%%%%%................%%%%%%.=", /* 20 */
    "=..............................=", /* 21 */
    "=.......----........----.......=", /* 22 drop-through bridges */
    "=..............................=", /* 23 */
    "=..F.B.....W........W.....B.F..=", /* 24 floor garden & dojo windows */
    "################################"  /* 25 (row 28) solid stone floor */
};

static const char * const arena_shrine[ARENA_ROWS] = {
    "########................########", /* 0  (row 3) stone roof + wide top wrap gap */
    "%..L........................L..%", /* 1 */
    "%...........TMMMMMMR...........%", /* 2  upper Torii shrine */
    "%.....----..P......P..----.....%", /* 3 */
    "%...........P......P...........%", /* 4 */
    "%...........========...........%", /* 5  upper Torii altar */
    "................................", /* 6  open side wrap corridor */
    "............########............", /* 7  center stone sanctuary */
    "............%%%%%%%%............", /* 8 */
    "%....----..............----....%", /* 9 */
    "%..L........................L..%", /* 10 */
    "######....................######", /* 11 flush stone wing ledges */
    "%%%%%%......--------......%%%%%%", /* 12 center bridge */
    "%.........TMMMMMMMMMMR.........%", /* 13 grand lower Torii gate */
    "..........P....LL....P..........", /* 14 open side wrap corridor */
    "..........P..........P..........", /* 15 open side wrap corridor */
    "..........P.========.P..........", /* 16 inner shrine dais */
    "%..----...P..........P...----..%", /* 17 */
    "%.........==........==.........%", /* 18 Torii timber plinths */
    "%.######................######.%", /* 19 lower turf terraces */
    "%.%%%%%%................%%%%%%.%", /* 20 */
    "%..............................%", /* 21 */
    "%.........--........--.........%", /* 22 stepping bridges */
    "%..............................%", /* 23 */
    "%...AA......^^^^^^^^......AA...%", /* 24 distant hills + center spike pit */
    "################################"  /* 25 (row 28) solid stone floor */
};

static const char * const arena_fort[ARENA_ROWS] = {
    "########....vvvvvvvv....########", /* 0  (row 3) stone roof + wrap chutes + ceiling spikes */
    "%..L........................L..%", /* 1 */
    "%.....----............----.....%", /* 2 */
    "%..............................%", /* 3 */
    "######....................######", /* 4  upper tower bastions */
    "%%%%%%......--------......%%%%%%", /* 5 */
    "................................", /* 6  open side wrap corridor */
    "............########............", /* 7  central stone keep */
    "............%%%%%%%%............", /* 8 */
    "%..W........................W..%", /* 9  arched fortress windows */
    "%..-----................-----..%", /* 10 mid catwalks */
    "%.......==............==.......%", /* 11 solid timber pillars */
    "%..L....==..========..==....L..%", /* 12 central timber beam */
    "######....................######", /* 13 mid stone bastions */
    "%%%%%%....................%%%%%%", /* 14 */
    "................................", /* 15 open side wrap corridor */
    "........----........----........", /* 16 lower catwalks */
    "%..L........................L..%", /* 17 */
    "%...======............======...%", /* 18 timber shelves */
    "######....................######", /* 19 lower stone bastions */
    "%%%%%%......--------......%%%%%%", /* 20 lower center bridge */
    "%..............................%", /* 21 */
    "%..............................%", /* 22 */
    "%..............................%", /* 23 */
    "%...^^^^................^^^^...%", /* 24 metallic floor spike traps */
    "##########..########..##########"  /* 25 (row 28) floor with twin wrap chutes */
};

static const char * const arena_peaks[ARENA_ROWS] = {
    "########................########", /* 0  (row 3) mountain overhangs + open sky wrap */
    "%..L........................L..%", /* 1 */
    "%..............................%", /* 2 */
    "%.........--........--.........%", /* 3  high cloud steps */
    "%..F........................F..%", /* 4  cliff bushes */
    "######......AAAAAAAA......######", /* 5  upper cliffs + mountain summit silhouette */
    "%%%%%%......########......%%%%%%", /* 6  high mountain ridge */
    "................................", /* 7  open wind wrap corridor */
    "%.....----............----.....%", /* 8  hanging bridges */
    "%..L........................L..%", /* 9  cliff torches */
    "%.......==............==.......%", /* 10 timber outcrops */
    "%..............................%", /* 11 */
    "%...........========...........%", /* 12 central sky pedestal */
    "%..-----................-----..%", /* 13 wing bridges */
    "................................", /* 14 open wind wrap corridor */
    "%.......====........====.......%", /* 15 lower timber outcrops */
    "%..L........................L..%", /* 16 */
    "%.....--................--.....%", /* 17 step bridges */
    "%..F........................F..%", /* 18 cliff bushes */
    "######....................######", /* 19 lower cliff islands */
    "%%%%%%....................%%%%%%", /* 20 */
    "%..............................%", /* 21 */
    "%.........------------.........%", /* 22 low chasm suspension bridge */
    "%..............................%", /* 23 */
    "%..^^^^..................^^^^..%", /* 24 cliff edge spikes */
    "########................########"  /* 25 (row 28) cliff bases + open abyss wrap */
};

static const char * const arena_temple[ARENA_ROWS] = {
    "==========............==========", /* 0  (row 3) timber roof + center vertical shaft */
    "=..L........................L..=", /* 1 */
    "=...TMMMMR............TMMMMR...=", /* 2  twin upper temple Torii gates */
    "=...P....P............P....P...=", /* 3 */
    "=...P----P............P----P...=", /* 4 */
    "=..............................=", /* 5 */
    "=.########............########.=", /* 6  solid upper stone terraces */
    "=.%%%%%%%%............%%%%%%%%.=", /* 7 */
    "................................", /* 8  open side wrap corridor */
    "=..............................=", /* 9 */
    "=...L......................L...=", /* 10 balcony torches */
    "=............------............=", /* 11 central floating bridge across shaft */
    "=...------............------...=", /* 12 powerup balconies */
    "=..............................=", /* 13 */
    "=..==......................==..=", /* 14 side steps */
    "................................", /* 15 open side wrap corridor */
    "....----................----....", /* 16 mid bridges */
    "=..............................=", /* 17 */
    "=...W.....--........--.....W...=", /* 18 temple windows & shaft ledges */
    "=.######................######.=", /* 19 lower stone terraces */
    "=.%%%%%%................%%%%%%.=", /* 20 */
    "=..............................=", /* 21 */
    "=.........--........--.........=", /* 22 lower shaft ledges */
    "=.L..........................L.=", /* 23 lower torches */
    "=...^^^^................^^^^...=", /* 24 floor spikes */
    "##########............##########"  /* 25 (row 28) temple floor + center wrap shaft */
};

static const char * const arena_castle[ARENA_ROWS] = {
    "########.....vvvvvv.....########", /* 0  (row 3) castle ramparts + ceiling spikes */
    "%..L........................L..%", /* 1 */
    "%.....----............----.....%", /* 2 */
    "%..............................%", /* 3 */
    "######....................######", /* 4  upper battlements */
    "%%%%%%......TMMMMMMR......%%%%%%", /* 5  upper central Torii throne vault */
    "............P......P............", /* 6  open side wrap corridor */
    "%...........P......P...........%", /* 7 */
    "%...--......========......--...%", /* 8  throne vault floor */
    "%..............................%", /* 9 */
    "%..W........................W..%", /* 10 symmetrical arched castle windows */
    "######..==............==..######", /* 11 mid-keep bastions + solid timber pillars */
    "%%%%%%..==..--------..==..%%%%%%", /* 12 center vault catwalk */
    "%..............................%", /* 13 */
    "................................", /* 14 open side wrap corridor */
    "......----............----......", /* 15 lower catwalks */
    "%..L........................L..%", /* 16 */
    "%...........========...........%", /* 17 central keep beam */
    "%..............................%", /* 18 */
    "######....................######", /* 19 lower keep bastions */
    "%%%%%%......--------......%%%%%%", /* 20 lower vault bridge */
    "%..............................%", /* 21 */
    "%..............................%", /* 22 */
    "%..............................%", /* 23 */
    "%..^^^^..................^^^^..%", /* 24 symmetrical spike trenches */
    "########....########....########"  /* 25 (row 28) foundation + twin wrap pits */
};

static const char * const * const all_arenas[ARENA_COUNT] = {
    arena_dojo,
    arena_shrine,
    arena_fort,
    arena_peaks,
    arena_temple,
    arena_castle
};

static const char * const arena_names[ARENA_COUNT] = {
    "BAMBOO DOJO",
    "TORII SHRINE",
    "ONI FORTRESS",
    "MISTY PEAKS",
    "CLOUD TEMPLE",
    "SHADOW KEEP"
};

/* Spawn tile coordinates (tile_x, tile_y inside arena 0..31, 0..25) */
static const unsigned char spawn_coords[ARENA_COUNT][4][2] = {
    /* DOJO */
    { {3, 3}, {27, 3}, {3, 17}, {27, 17} },
    /* SHRINE */
    { {2, 9}, {28, 9}, {3, 17}, {27, 17} },
    /* FORT */
    { {2, 2}, {28, 2}, {2, 17}, {28, 17} },
    /* PEAKS */
    { {2, 3}, {28, 3}, {2, 17}, {28, 17} },
    /* TEMPLE */
    { {3, 4}, {27, 4}, {3, 17}, {27, 17} },
    /* CASTLE */
    { {2, 2}, {28, 2}, {2, 17}, {28, 17} }
};

/* Powerup pedestal tile coordinates (tile_x, tile_y inside arena 0..31, 0..25) */
static const unsigned char pup_coords[ARENA_COUNT][MAX_PUPS][2] = {
    /* DOJO: high bridge & pagoda sanctuary */
    { {15, 2}, {15, 8} },
    /* SHRINE: upper Torii altar & mid bridge */
    { {15, 4}, {15, 11} },
    /* FORT: mid beam & lower bridge */
    { {15, 11}, {15, 19} },
    /* PEAKS: mid sky pedestal & low chasm bridge */
    { {15, 11}, {15, 21} },
    /* TEMPLE: left & right balconies */
    { {6, 11}, {25, 11} },
    /* CASTLE: upper Torii vault & lower vault bridge */
    { {15, 7}, {15, 19} }
};

const char *arena_name_b0(unsigned char idx) {
    if (idx >= ARENA_COUNT) idx = 0;
    return arena_names[idx];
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

    /* Setup moving hazards across arenas */
    h_active[0] = 0;
    h_active[1] = 0;
    if (idx == ARENA_FORT) {
        h_active[0] = 1;
        h_x[0] = 72;  h_y[0] = ARENA_Y_TOP + 72;
        h_vx[0] = 1;  h_vy[0] = 0;
        h_minx[0] = 40; h_maxx[0] = 208;
        h_miny[0] = h_y[0]; h_maxy[0] = h_y[0];

        h_active[1] = 1;
        h_x[1] = 176; h_y[1] = ARENA_Y_TOP + 120;
        h_vx[1] = -1; h_vy[1] = 0;
        h_minx[1] = 40; h_maxx[1] = 208;
        h_miny[1] = h_y[1]; h_maxy[1] = h_y[1];
    } else if (idx == ARENA_SHRINE) {
        h_active[0] = 1;
        h_x[0] = 124; h_y[0] = ARENA_Y_TOP + 152;
        h_vx[0] = 1;  h_vy[0] = 0;
        h_minx[0] = 88; h_maxx[0] = 160;
        h_miny[0] = h_y[0]; h_maxy[0] = h_y[0];
    } else if (idx == ARENA_PEAKS) {
        h_active[0] = 1;
        h_x[0] = 96;  h_y[0] = ARENA_Y_TOP + 88;
        h_vx[0] = 1;  h_vy[0] = 0;
        h_minx[0] = 48; h_maxx[0] = 200;
        h_miny[0] = h_y[0]; h_maxy[0] = h_y[0];
    } else if (idx == ARENA_TEMPLE) {
        /* Vertical patrolling hazard inside center temple shaft */
        h_active[0] = 1;
        h_x[0] = 124; h_y[0] = ARENA_Y_TOP + 96;
        h_vx[0] = 0;  h_vy[0] = 1;
        h_minx[0] = 124; h_maxx[0] = 124;
        h_miny[0] = ARENA_Y_TOP + 32; h_maxy[0] = ARENA_Y_TOP + 168;
    } else if (idx == ARENA_CASTLE) {
        h_active[0] = 1;
        h_x[0] = 80;  h_y[0] = ARENA_Y_TOP + 104;
        h_vx[0] = 1;  h_vy[0] = 0;
        h_minx[0] = 44; h_maxx[0] = 204;
        h_miny[0] = h_y[0]; h_maxy[0] = h_y[0];

        h_active[1] = 1;
        h_x[1] = 124; h_y[1] = ARENA_Y_TOP + 88;
        h_vx[1] = 0;  h_vy[1] = 1;
        h_minx[1] = 124; h_maxx[1] = 124;
        h_miny[1] = ARENA_Y_TOP + 72; h_maxy[1] = ARENA_Y_TOP + 128;
    }
}

void restore_banner_area_b0(unsigned char idx) {
    const char * const *rows;
    unsigned char sr, c, t, col;
    unsigned char nt_row[24];

    if (idx >= ARENA_COUNT) idx = 0;
    rows = all_arenas[idx];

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
