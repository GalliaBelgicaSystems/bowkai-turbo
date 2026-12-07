#include "game.h"
#include "splash_logo_map.h"

static void put_str(unsigned char x, unsigned char y, const char *s) {
    vram_adr(NTADR_A(x, y));
    while (*s) {
        vram_put((unsigned char)*s++);
    }
}

static const char *slot_label(unsigned char s) {
    if (s == SLOT_HUMAN) return "HUMAN";
    if (s == SLOT_CPU)   return "CPU  ";
    return "OFF  ";
}

static const char *menu_slot_text(unsigned char i) {
    if (game_mode == MODE_TRIALS || game_mode == MODE_ADVENTURE) {
        return (i == 0) ? "HUMAN" : "---  ";
    }
    return slot_label(slot_cfg[i]);
}

static const char *bot_diff_label(unsigned char d) {
    if (d == BOT_EASY) return "EASY  ";
    if (d == BOT_HARD) return "HARD  ";
    return "MEDIUM";
}

static const char *mode_label(unsigned char m) {
    if (m == MODE_TEAMS)     return "TEAMS 2V2";
    if (m == MODE_TRIALS)    return "TRIALS   ";
    if (m == MODE_ADVENTURE) return "ADVENTURE";
    return "FFA      ";
}

static const char *variant_label(unsigned char v) {
    if (v == VAR_WINGS)   return "WINGS UP ";
    if (v == VAR_SHIELD)  return "SHIELDS  ";
    if (v == VAR_BOMBS)   return "BOMBS    ";
    if (v == VAR_ONESHOT) return "ONE-SHOT ";
    return "CLASSIC  ";
}

static const char * const adv_stage_lbls[ADV_STAGE_COUNT] = {
    "STAGE 1     ",
    "STAGE 2     ",
    "STAGE 3 GEN ",
    "STAGE 4 GEN "
};

static const char *arena_opt_label(unsigned char a) {
    if (game_mode == MODE_ADVENTURE) {
        return adv_stage_lbls[adv_stage_opt & 3];
    }
    return arena_menu_label_b0(a);
}

void draw_splash_screen_b0(void) {
    unsigned char r;
    vram_adr(NAMETABLE_A);
    vram_fill(TILE_EMPTY, 960);

    vram_adr(0x23C0);
    vram_fill(0x00, 64);

    for (r = 0; r < SPLASH_LOGO_H; r++) {
        vram_adr(NTADR_A(SPLASH_LOGO_X, (unsigned char)(SPLASH_LOGO_Y + r)));
        vram_write(&splash_logo_map[r * SPLASH_LOGO_W], SPLASH_LOGO_W);
    }
}

void draw_title_screen_b0(void) {
    unsigned char i;
    unsigned char attr[64];

    vram_adr(NAMETABLE_A);
    vram_fill(TILE_EMPTY, 960);

    /* Top lanterns & Torii canopy */
    vram_adr(NTADR_A(2, 2));
    vram_put(TILE_LANTERN);
    vram_adr(NTADR_A(29, 2));
    vram_put(TILE_LANTERN);

    vram_adr(NTADR_A(5, 2));
    vram_put(TILE_TORII_L);
    for (i = 0; i < 20; i++) vram_put(TILE_TORII_M);
    vram_put(TILE_TORII_R);

    /* Big beveled BOWKAI logo (20x2 tiles at cols 6..25, rows 5..6) */
    for (i = 0; i < TITLE_LOGO_H; i++) {
        vram_adr(NTADR_A(TITLE_LOGO_X, (unsigned char)(TITLE_LOGO_Y + i)));
        vram_write(&title_logo_map[i * TITLE_LOGO_W], TITLE_LOGO_W);
    }

    put_str(6, 8, "*  T  U  R  B  O  *");

    vram_adr(NTADR_A(4, 10));
    vram_fill(TILE_DIVIDER, 24);

    put_str(6, 12, "8-BIT ARCHERY COMBAT");
    put_str(10, 15, "PRESS START");

    /* Bottom scenic Torii & garden diorama (rows 19..23) */
    vram_adr(NTADR_A(12, 19));
    vram_put(TILE_TORII_L);
    for (i = 0; i < 6; i++) vram_put(TILE_TORII_M);
    vram_put(TILE_TORII_R);
    for (i = 20; i <= 22; i++) {
        vram_adr(NTADR_A(12, i));
        vram_put(TILE_TORII_P);
        vram_adr(NTADR_A(19, i));
        vram_put(TILE_TORII_P);
    }
    vram_adr(NTADR_A(15, 21));
    vram_put(TILE_LANTERN);
    vram_put(TILE_LANTERN);

    vram_adr(NTADR_A(3, 22));
    vram_put(TILE_BAMBOO_LF);
    vram_adr(NTADR_A(5, 22));
    vram_put(TILE_BAMBOO);
    vram_adr(NTADR_A(26, 22));
    vram_put(TILE_BAMBOO);
    vram_adr(NTADR_A(28, 22));
    vram_put(TILE_BAMBOO_LF);

    vram_adr(NTADR_A(0, 23));
    vram_fill(TILE_STONE_TOP, 12);
    vram_fill(TILE_WOOD, 8);
    vram_fill(TILE_STONE_TOP, 12);

    vram_adr(NTADR_A(4, 24));
    vram_fill(TILE_DIVIDER, 24);
    put_str(5, 26, "GALLIA BELGICA SYSTEMS");

    /* Attributes: Pal 0 (0..7), Pal 3 gold (8..17), Pal 0/1 diorama (18..23), Pal 3 credit (24..29) */
    for (i = 0; i < 64; i++) attr[i] = 0xFF;
    for (i = 0; i < 16; i++) attr[i] = 0x00;  /* rows 0..7: Pal 0 */
    for (i = 32; i < 40; i++) attr[i] = 0x0F; /* rows 16..17 Pal 3, rows 18..19 Pal 0 */
    for (i = 40; i < 48; i++) {
        attr[i] = (i == 43 || i == 44) ? 0x00 : 0x50; /* rows 20..21 Pal 0, rows 22..23 Pal 1 (except center timber) */
    }
    vram_adr(0x23C0);
    vram_write(attr, 64);
}

void build_title_blink_b0(unsigned char *buf, unsigned char show) {
    static const char txt_on[11] = "PRESS START";
    unsigned char i;
    unsigned int adr = NTADR_A(10, 15);
    buf[0] = (unsigned char)(adr >> 8) | NT_UPD_HORZ;
    buf[1] = (unsigned char)(adr & 0xFF);
    buf[2] = 11;
    for (i = 0; i < 11; i++) {
        buf[3 + i] = show ? (unsigned char)txt_on[i] : TILE_EMPTY;
    }
    buf[14] = NT_UPD_EOF;
}

void draw_menu_screen_b0(void) {
    unsigned char i;
    unsigned char attr[64];

    /* Clear nametable A */
    vram_adr(NAMETABLE_A);
    vram_fill(TILE_EMPTY, 960);

    /* Decorative top border & Japanese motif */
    vram_adr(NTADR_A(2, 2));
    vram_put(TILE_LANTERN);
    vram_adr(NTADR_A(29, 2));
    vram_put(TILE_LANTERN);

    vram_adr(NTADR_A(5, 2));
    vram_put(TILE_TORII_L);
    for (i = 0; i < 20; i++) vram_put(TILE_TORII_M);
    vram_put(TILE_TORII_R);

    put_str(8, 4,  "B  O  W  K  A  I");
    put_str(6, 6,  "8-BIT TURBO ARCHERY");

    vram_adr(NTADR_A(4, 7));
    vram_fill(TILE_DIVIDER, 24);

    /* Menu items: Mode first, then P1..P4 player slots, then match settings (rows 9..22) */
    put_str(8, 9,  "MODE  :");
    put_str(16, 9,  mode_label(game_mode));

    put_str(8, 11, "P1    :");
    put_str(16, 11, menu_slot_text(0));

    put_str(8, 12, "P2    :");
    put_str(16, 12, menu_slot_text(1));

    put_str(8, 13, "P3    :");
    put_str(16, 13, menu_slot_text(2));

    put_str(8, 14, "P4    :");
    put_str(16, 14, menu_slot_text(3));

    put_str(8, 15, "ARENA :");
    put_str(16, 15, arena_opt_label(arena_opt));

    put_str(8, 16, "MATCH :");
    put_str(16, 16, target_wins == 5 ? "FIRST TO 5" : "FIRST TO 3");

    put_str(8, 17, "BOTS  :");
    put_str(16, 17, bot_diff_label(bot_diff));

    put_str(8, 18, "SPEED :");
    put_str(16, 18, turbo_mode ? "TURBO " : "NORMAL");

    put_str(8, 19, "RULES :");
    put_str(16, 19, variant_label(variant_mode));

    put_str(8, 20, "MUSIC :");
    put_str(16, 20, music_on ? "ON " : "OFF");

    put_str(8, 22, "START MATCH!");

    vram_adr(NTADR_A(4, 23));
    vram_fill(TILE_DIVIDER, 24);

    put_str(4, 24, "8-AIM  2X:DASH  DN:DUCK");
    put_str(4, 25, "A:JUMP  B:SHOOT / CATCH");
    put_str(4, 26, "DN+A:DROP   START:PAUSE");
    put_str(4, 27, "FFA/TEAMS/TRIAL/ADVNTUR");

    /* Attributes: Pal 0 for Torii/Lantern/Title, Pal 3 gold for menu & controls */
    for (i = 0; i < 64; i++) attr[i] = 0xFF; /* Pal 3 default */
    /* Rows 0..7 (attr 0..15): Pal 0 warm vermilion/cream */
    for (i = 0; i < 16; i++) attr[i] = 0x00;
    vram_adr(0x23C0);
    vram_write(attr, 64);
}

static const unsigned char menu_cur_rows[12] = {9, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 22};

void update_menu_cursor_b0(unsigned char cursor) {
    unsigned char i;
    for (i = 0; i < 12; i++) {
        vram_adr(NTADR_A(6, menu_cur_rows[i]));
        vram_put(i == cursor ? TILE_CURSOR : TILE_EMPTY);
    }
}

void build_menu_vram_update_b0(unsigned char *buf, unsigned char old_cur, unsigned char new_cur, unsigned char opt_changed) {
    unsigned char pos = 0;
    unsigned int adr;
    const char *s;
    unsigned char len;

    if (old_cur != new_cur) {
        adr = NTADR_A(6, menu_cur_rows[old_cur]);
        buf[pos++] = (unsigned char)(adr >> 8);
        buf[pos++] = (unsigned char)(adr & 0xFF);
        buf[pos++] = TILE_EMPTY;

        adr = NTADR_A(6, menu_cur_rows[new_cur]);
        buf[pos++] = (unsigned char)(adr >> 8);
        buf[pos++] = (unsigned char)(adr & 0xFF);
        buf[pos++] = TILE_CURSOR;
    }

    if (opt_changed && new_cur < 11) {
        if (new_cur == 0) {
            unsigned char i;
            s = mode_label(game_mode);
            len = 9;
            adr = NTADR_A(16, menu_cur_rows[0]);
            buf[pos++] = (unsigned char)(adr >> 8) | NT_UPD_HORZ;
            buf[pos++] = (unsigned char)(adr & 0xFF);
            buf[pos++] = len;
            while (len--) {
                buf[pos++] = (unsigned char)*s++;
            }
            for (i = 0; i < MAX_PLAYERS; i++) {
                s = menu_slot_text(i);
                adr = NTADR_A(16, menu_cur_rows[1 + i]);
                buf[pos++] = (unsigned char)(adr >> 8) | NT_UPD_HORZ;
                buf[pos++] = (unsigned char)(adr & 0xFF);
                buf[pos++] = 5;
                for (len = 0; len < 5; len++) buf[pos++] = (unsigned char)s[len];
            }
            s = arena_opt_label(arena_opt);
            adr = NTADR_A(16, menu_cur_rows[5]);
            buf[pos++] = (unsigned char)(adr >> 8) | NT_UPD_HORZ;
            buf[pos++] = (unsigned char)(adr & 0xFF);
            buf[pos++] = 12;
            for (len = 0; len < 12; len++) buf[pos++] = (unsigned char)s[len];
            buf[pos] = NT_UPD_EOF;
            return;
        } else if (new_cur <= 4) {
            s = menu_slot_text(new_cur - 1);
            len = 5;
        } else if (new_cur == 5) {
            s = arena_opt_label(arena_opt);
            len = 12;
        } else if (new_cur == 6) {
            s = (target_wins == 5) ? "FIRST TO 5" : "FIRST TO 3";
            len = 10;
        } else if (new_cur == 7) {
            s = bot_diff_label(bot_diff);
            len = 6;
        } else if (new_cur == 8) {
            s = turbo_mode ? "TURBO " : "NORMAL";
            len = 6;
        } else if (new_cur == 9) {
            s = variant_label(variant_mode);
            len = 9;
        } else {
            s = music_on ? "ON " : "OFF";
            len = 3;
        }
        adr = NTADR_A(16, menu_cur_rows[new_cur]);
        buf[pos++] = (unsigned char)(adr >> 8) | NT_UPD_HORZ;
        buf[pos++] = (unsigned char)(adr & 0xFF);
        buf[pos++] = len;
        while (len--) {
            buf[pos++] = (unsigned char)*s++;
        }
    }

    buf[pos] = NT_UPD_EOF;
}

void draw_hud_static_b0(void) {
    unsigned char i;
    /* Clear top 3 rows (rows 0..2); row 0 is NTSC overscan, row 1 is HUD, row 2 is divider */
    vram_adr(NAMETABLE_A);
    vram_fill(TILE_EMPTY, 96);

    if (game_mode == MODE_ADVENTURE) {
        put_str(0, 1, "P1");
        for (i = 0; i < ADV_MAX_HP; i++) vram_put(TILE_HEART_FULL);
        vram_put(TILE_EMPTY);
        for (i = 0; i < MAX_AMMO; i++) vram_put(TILE_AMMO_FULL);
        put_str(11, 1, "STG ");
        vram_put('1' + adv.stage);
    } else if (game_mode == MODE_TRIALS) {
        put_str(0, 1, "P1");
        vram_put(TILE_STAR_FULL);
        put_str(9, 1, "TRIALS  TGT:6  T:00");
    } else {
        for (i = 0; i < MAX_PLAYERS; i++) {
            unsigned char x = i << 3;
            if (slot_cfg[i] == SLOT_OFF) {
                put_str(x + 1, 1, "P");
                vram_put('1' + i);
                put_str(x + 3, 1, "OFF");
            } else {
                put_str(x, 1, "P");
                vram_put('1' + i);
                vram_put(TILE_STAR_FULL);
            }
        }
    }

    /* Row 2: thin divider */
    vram_adr(NTADR_A(0, 2));
    vram_fill(TILE_DIVIDER, 32);
}

void adv_clear_arena_nt_b0(void) {
    vram_adr(NTADR_A(0, 3));
    vram_fill(TILE_EMPTY, 27 * 32);
    vram_adr(0x23C8);
    vram_fill(0x00, 56);
}

void draw_banner_b0(const char *line1, const char *line2) {
    unsigned char len1 = 0, len2 = 0, x1, x2, i;
    const char *p;

    p = line1; while (*p++) len1++;
    p = line2; while (*p++) len2++;

    /* Clear banner box rows 12..16 cols 4..27 */
    for (i = 12; i <= 16; i++) {
        vram_adr(NTADR_A(4, i));
        vram_fill(TILE_EMPTY, 24);
    }
    vram_adr(NTADR_A(4, 12));
    vram_fill(TILE_DIVIDER, 24);
    vram_adr(NTADR_A(4, 16));
    vram_fill(TILE_DIVIDER, 24);

    if (len1 > 0) {
        x1 = (32 - len1) >> 1;
        put_str(x1, 13, line1);
    }
    if (len2 > 0) {
        x2 = (32 - len2) >> 1;
        put_str(x2, 15, line2);
    }
}

void draw_award_banner_b0(const char *line1, const char *line2, const char *line3) {
    unsigned char l1 = 0, l2 = 0, l3 = 0, i;
    const char *p;

    p = line1; while (*p++) l1++;
    p = line2; while (*p++) l2++;
    p = line3; while (*p++) l3++;

    for (i = 11; i <= 17; i++) {
        vram_adr(NTADR_A(3, i));
        vram_fill(TILE_EMPTY, 26);
    }
    vram_adr(NTADR_A(3, 11));
    vram_fill(TILE_DIVIDER, 26);
    vram_adr(NTADR_A(3, 17));
    vram_fill(TILE_DIVIDER, 26);

    if (l1 > 0) put_str((32 - l1) >> 1, 12, line1);
    if (l2 > 0) put_str((32 - l2) >> 1, 14, line2);
    if (l3 > 0) put_str((32 - l3) >> 1, 16, line3);
}

void init_title_demo_b0(void) {
    static const unsigned char ix[4] = { 28, 76, 168, 212 };
    unsigned char i;
    for (i = 0; i < MAX_PLAYERS; i++) {
        p_active[i] = 1;
        p_alive[i] = 1;
        p_px[i] = ix[i];
        p_py[i] = 170;
        p_vx[i] = (i < 2) ? 1 : -1;
        p_vy[i] = 0;
        p_facing[i] = (i < 2) ? 0 : 1;
        p_aim[i] = p_facing[i] ? DIR_W : DIR_E;
        p_ground[i] = 1;
        p_wall[i] = 0;
        p_draw[i] = 0;
        p_duck[i] = 0;
        p_catch[i] = 0;
        p_invuln[i] = 0;
        p_cloak[i] = 0;
        p_shield[i] = 0;
        p_wings[i] = 0;
        p_ammo[i] = 2;
        p_aitmr[i] = (unsigned char)(12 + (i << 3));
        p_anim[i] = 0;
    }
    for (i = 0; i < MAX_ARROWS; i++) {
        a_state[i] = ARROW_FREE;
        a_kind[i] = ARR_NORMAL;
    }
    for (i = 0; i < MAX_PARTICLES; i++) pt_tmr[i] = 0;
}

static const char * const adv_stage_names[ADV_STAGE_COUNT] = {
    "BAMBOO GAUNTLET",
    "ONI CITADEL",
    "MIST TEMPLE",
    "DEMON SPIRE"
};

const char *adv_stage_name_b0(unsigned char stage) {
    if (stage >= ADV_STAGE_COUNT) stage = 0;
    return adv_stage_names[stage];
}

static void adv_put_nt_tile_b0(unsigned char col, unsigned char row, unsigned char tile) {
    unsigned int base = (col & 32) ? NAMETABLE_B : NAMETABLE_A;
    vram_adr(base + ((unsigned int)row << 5) + (col & 31));
    vram_put(tile);
}

void adv_draw_banner_b0(const char *line1, const char *line2) {
    unsigned char c0 = (unsigned char)(adv.cam_x >> 3);
    unsigned char len1 = 0, len2 = 0, x1, x2, r, i;
    const char *p;

    p = line1; while (*p++) len1++;
    p = line2; while (*p++) len2++;

    for (r = 12; r <= 16; r++) {
        unsigned char fill = (r == 12 || r == 16) ? TILE_DIVIDER : TILE_EMPTY;
        for (i = 0; i < 24; i++) {
            adv_put_nt_tile_b0((unsigned char)(c0 + 4 + i), r, fill);
        }
    }
    if (len1 > 0) {
        x1 = (32 - len1) >> 1;
        for (i = 0; i < len1; i++) {
            adv_put_nt_tile_b0((unsigned char)(c0 + x1 + i), 13, (unsigned char)line1[i]);
        }
    }
    if (len2 > 0) {
        x2 = (32 - len2) >> 1;
        for (i = 0; i < len2; i++) {
            adv_put_nt_tile_b0((unsigned char)(c0 + x2 + i), 15, (unsigned char)line2[i]);
        }
    }
}

void build_match_award_b0(char *out) {
    unsigned char i, best_c = 0, ci = 0, best_s = 0, si = 0, best_k = 0, ki = 0, best_sh = 0, shi = 0;
    const char *tag = "SURVIVOR";
    unsigned char pid = 0;
    for (i = 0; i < MAX_PLAYERS; i++) {
        if (!p_active[i]) continue;
        if (stat_catches[i] > best_c) { best_c = stat_catches[i]; ci = i; }
        if (stat_stomps[i] > best_s)  { best_s = stat_stomps[i];  si = i; }
        if (stat_kills[i] > best_k)   { best_k = stat_kills[i];   ki = i; }
        if (stat_shots[i] > best_sh)  { best_sh = stat_shots[i]; shi = i; }
    }
    if (best_s > 0)       { pid = si; tag = "STOMPER"; }
    else if (best_c > 0)  { pid = ci; tag = "CATCH KING"; }
    else if (best_k > 0)  { pid = ki; tag = "SHARPSHOOTER"; }
    else if (best_sh > 0) { pid = shi; tag = "TRIGGER HAPPY"; }

    out[0] = 'P'; out[1] = '1' + pid; out[2] = ':'; out[3] = ' ';
    for (i = 0; tag[i]; i++) out[4 + i] = tag[i];
    out[4 + i] = '\0';
}
