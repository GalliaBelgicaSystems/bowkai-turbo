#include "game.h"
#include "arenas_content.h"

unsigned char puff_tmr[MAX_PUFFS];
unsigned char puff_x[MAX_PUFFS];
unsigned char puff_y[MAX_PUFFS];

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

void load_arena_b3(unsigned char idx) {
    const char * const *rows;
    unsigned char r, c, t, col;
    unsigned char nt_row[32];
    unsigned char attr[64];
    unsigned int off;

    if (idx >= ARENA_COUNT) idx = 0;
    MMC1_SET_CHR0(0);
    mmc1_set_chr1(1);
    rows = all_arenas[idx];
    arena_has_spikes = arena_has_spikes_tbl[idx];

    /* Clear attribute table and portal pair */
    for (c = 0; c < 64; c++) attr[c] = 0;
    portal_cnt = 0;

    /* Populate arena_map in WRAM ($6000) and stream nametable rows 3..28 */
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
        if (game_mode == MODE_TRIALS) {
            p_active[c] = (c == 0) ? SLOT_HUMAN : SLOT_OFF;
            p_alive[c]  = (c == 0) ? 1 : 0;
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
    for (c = 0; c < MAX_PUFFS; c++) puff_tmr[c] = 0;
    pup_msg_tmr = 0;

    /* Spawn initial TowerFall powerups on arena pedestals (inactive in Trials) */
    for (c = 0; c < MAX_PUPS; c++) {
        pup_x[c] = pup_coords[idx][c][0] << 3;
        pup_y[c] = (pup_coords[idx][c][1] << 3) + ARENA_Y_TOP;
        pup_type[c] = (game_mode == MODE_TRIALS) ? PUP_NONE : (unsigned char)(((idx + round_num + c) & 7) + 1);
        pup_tmr[c] = 0;
    }

    /* Initialize Trials targets if in MODE_TRIALS */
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
    } else {
        for (c = 0; c < MAX_TARGETS; c++) tr_alive[c] = 0;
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

void restore_banner_area_b3(unsigned char idx) {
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
            if (col == COL_CRACKED && arena_map[(ar << 5) + c + 4] == COL_EMPTY) {
                t = TILE_EMPTY;
            }
            nt_row[c] = t;
        }
        vram_adr(NTADR_A(4, sr));
        vram_write(nt_row, 24);
    }
}

static const unsigned char puff_quad_base[4] = {
    SPR_PUFF_F2, SPR_PUFF_F3, SPR_PUFF_F4, SPR_PUFF_F5
};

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

void smoke_step_oam_b3(void) {
    unsigned char i, raw, rem, f, cx, cy, base, cnt, k, pal;
    unsigned char lx, rx, ty, by, t;

    if (game_state == STATE_PAUSED) return;
    if (game_state == STATE_ROUND_IN || game_state == STATE_TITLE ||
        game_state == STATE_MENU || game_state == STATE_SPLASH) {
        for (i = 0; i < MAX_PUFFS; i++) puff_tmr[i] = 0;
        return;
    }
    if (game_mode == MODE_ADVENTURE && game_state != STATE_PLAY) {
        for (i = 0; i < MAX_PUFFS; i++) puff_tmr[i] = 0;
        return;
    }

    if (game_mode == MODE_ADVENTURE && adv.clear == 2) {
        raw = puff_tmr[0];
        if (raw == 0) return;
        if (raw > 30)      f = 0;
        else if (raw > 24) f = 1;
        else if (raw > 18) f = 2;
        else if (raw > 12) f = 3;
        else if (raw > 6)  f = 4;
        else               f = 5;
        puff_tmr[0] = (unsigned char)(raw - 1);
        teleport_oam_b3(f);
        return;
    }

    for (i = 0; i < MAX_PUFFS; i++) {
        raw = puff_tmr[i];
        if (raw == 0) continue;
        if (raw & 0x80) {
            rem = (unsigned char)(raw & 0x7F);
            f = (unsigned char)(5 - ((rem - 1) >> 3));
            if (f > 5) f = 5;
            rem--;
            puff_tmr[i] = rem ? (unsigned char)(0x80 | rem) : 0;
        } else {
            if (raw > 30)      f = 0;
            else if (raw > 24) f = 1;
            else if (raw > 18) f = 2;
            else if (raw > 12) f = 3;
            else if (raw > 6)  f = 4;
            else               f = 5;
            puff_tmr[i] = (unsigned char)(raw - 1);
        }

        cx = puff_x[i];
        cy = puff_y[i];
        if (cx < 16) cx = 16;
        else if (cx > 240) cx = 240;
        if (cy < 24) cy = 24;
        else if (cy > 212) cy = 212;

        pal = (game_mode != MODE_ADVENTURE) ? i : 1;

        if (f == 0) {
            if (spr_idx < 252) {
                zp_sx = (unsigned char)(cx - 4);
                zp_sy = (unsigned char)(cy - 4);
                zp_st = SPR_PUFF_F0;
                zp_sa = (game_mode != MODE_ADVENTURE) ? pal : 3;
                fast_spr();
            }
        } else if (f == 1) {
            if (spr_idx < 240) {
                lx = (unsigned char)(cx - 8);
                ty = (unsigned char)(cy - 8);
                zp_st = SPR_PUFF_F1;
                zp_sx = lx; zp_sy = ty; zp_sa = pal;                                            fast_spr();
                zp_sx = cx; zp_sy = ty; zp_sa = (unsigned char)(pal | OAM_FLIP_H);              fast_spr();
                zp_sx = lx; zp_sy = cy; zp_sa = (unsigned char)(pal | OAM_FLIP_V);              fast_spr();
                zp_sx = cx; zp_sy = cy; zp_sa = (unsigned char)(pal | OAM_FLIP_H | OAM_FLIP_V); fast_spr();
            }
        } else {
            base = puff_quad_base[f - 2];
            cnt = (f == 5) ? 3 : 4;
            for (k = 0; k < cnt; k++) {
                if (spr_idx >= 240) break;
                lx = (k & 1) ? (unsigned char)(cx - 8) : (unsigned char)(cx - 16);
                rx = (k & 1) ? cx                      : (unsigned char)(cx + 8);
                ty = (k & 2) ? (unsigned char)(cy - 8) : (unsigned char)(cy - 16);
                by = (k & 2) ? cy                      : (unsigned char)(cy + 8);
                t = (unsigned char)(base + k);
                zp_st = t;
                zp_sx = lx; zp_sy = ty; zp_sa = pal;                                            fast_spr();
                zp_sx = rx; zp_sy = ty; zp_sa = (unsigned char)(pal | OAM_FLIP_H);              fast_spr();
                zp_sx = lx; zp_sy = by; zp_sa = (unsigned char)(pal | OAM_FLIP_V);              fast_spr();
                zp_sx = rx; zp_sy = by; zp_sa = (unsigned char)(pal | OAM_FLIP_H | OAM_FLIP_V); fast_spr();
            }
        }
    }
}
