#include "game.h"
#include "sfx.h"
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
    if (game_mode == MODE_TRIALS) {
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
    if (m == MODE_TEAMS)  return "TEAMS 2V2";
    if (m == MODE_TRIALS) return "TRIALS   ";
    return "FFA      ";
}

static const char *variant_label(unsigned char v) {
    if (v == VAR_WINGS)   return "WINGS UP ";
    if (v == VAR_SHIELD)  return "SHIELDS  ";
    if (v == VAR_BOMBS)   return "BOMBS    ";
    if (v == VAR_ONESHOT) return "ONE-SHOT ";
    return "CLASSIC  ";
}

static void fmt_adv_stage(char *dst) {
    unsigned char i;
    for (i = 0; i < 6; i++) dst[i] = "STAGE "[i];
    dst[6] = '1' + (adv_stage_opt & 3);
    for (i = 7; i < 12; i++) dst[i] = TILE_EMPTY;
    dst[12] = '\0';
}

static const char *arena_opt_label(unsigned char a) {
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

static unsigned char slen(const char *s) {
    unsigned char n = 0;
    while (*s++) n++;
    return n;
}

static void draw_torii_header(void) {
    unsigned char i;
    vram_adr(NAMETABLE_A);
    vram_fill(TILE_EMPTY, 960);

    vram_adr(NTADR_A(2, 2));
    vram_put(TILE_LANTERN);
    vram_adr(NTADR_A(29, 2));
    vram_put(TILE_LANTERN);

    vram_adr(NTADR_A(5, 2));
    vram_put(TILE_TORII_L);
    for (i = 0; i < 20; i++) vram_put(TILE_TORII_M);
    vram_put(TILE_TORII_R);
}

void draw_title_screen_b0(void) {
    unsigned char i;
    unsigned char attr[64];

    draw_torii_header();

    /* Big beveled BOWKAI logo (20x2 tiles at cols 6..25, rows 5..6) */
    for (i = 0; i < TITLE_LOGO_H; i++) {
        vram_adr(NTADR_A(TITLE_LOGO_X, (unsigned char)(TITLE_LOGO_Y + i)));
        vram_write(&title_logo_map[i * TITLE_LOGO_W], TITLE_LOGO_W);
    }

    put_str(6, 8, "*  T  U  R  B  O  *");

    vram_adr(NTADR_A(4, 10));
    vram_fill(TILE_DIVIDER, 24);

    put_str(6, 12, "8-BIT ARCHERY COMBAT");
    put_str(9, 14, "ADVENTURE MODE");
    put_str(9, 16, "MULTIPLAYER");
    vram_adr(NTADR_A(7, title_sel ? 16 : 14));
    vram_put(TILE_CURSOR);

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

void build_title_cur_b0(unsigned char *buf, unsigned char sel) {
    unsigned int a0 = NTADR_A(7, 14);
    unsigned int a1 = NTADR_A(7, 16);
    buf[0] = (unsigned char)(a0 >> 8);
    buf[1] = (unsigned char)(a0 & 0xFF);
    buf[2] = sel ? TILE_EMPTY : TILE_CURSOR;
    buf[3] = (unsigned char)(a1 >> 8);
    buf[4] = (unsigned char)(a1 & 0xFF);
    buf[5] = sel ? TILE_CURSOR : TILE_EMPTY;
    buf[6] = NT_UPD_EOF;
}

void draw_menu_screen_b0(void) {
    unsigned char i;
    unsigned char attr[64];

    draw_torii_header();

    put_str(8, 4,  "B  O  W  K  A  I");
    put_str(6, 6,  (game_mode == MODE_ADVENTURE) ? "  ADVENTURE MODE  " : "MULTIPLAYER  SETUP");

    vram_adr(NTADR_A(4, 7));
    vram_fill(TILE_DIVIDER, 24);

    if (game_mode == MODE_ADVENTURE) {
        char stg[13];
        fmt_adv_stage(stg);
        put_str(8, 11, "STAGE :");
        put_str(16, 11, stg);
        put_str(8, 14, "MUSIC :");
        put_str(16, 14, music_on ? "ON " : "OFF");
        put_str(8, 17, "START QUEST!");
    } else {
        static const char * const mp_lbls[6] = {
            "ARENA :", "MATCH :", "BOTS  :", "SPEED :", "RULES :", "MUSIC :"
        };
        const char *mp_vals[6];
        mp_vals[0] = arena_opt_label(arena_opt);
        mp_vals[1] = target_wins == 5 ? "FIRST TO 5" : "FIRST TO 3";
        mp_vals[2] = bot_diff_label(bot_diff);
        mp_vals[3] = turbo_mode ? "TURBO " : "NORMAL";
        mp_vals[4] = variant_label(variant_mode);
        mp_vals[5] = music_on ? "ON " : "OFF";

        put_str(8, 9,  "MODE  :");
        put_str(16, 9,  mode_label(game_mode));

        for (i = 0; i < MAX_PLAYERS; i++) {
            vram_adr(NTADR_A(8, (unsigned char)(11 + i)));
            vram_put('P');
            vram_put('1' + i);
            vram_put(' '); vram_put(' '); vram_put(' '); vram_put(' '); vram_put(':');
            put_str(16, (unsigned char)(11 + i), menu_slot_text(i));
        }

        for (i = 0; i < 6; i++) {
            put_str(8, (unsigned char)(15 + i), mp_lbls[i]);
            put_str(16, (unsigned char)(15 + i), mp_vals[i]);
        }
        put_str(8, 22, "START MATCH!");
    }

    vram_adr(NTADR_A(4, 23));
    vram_fill(TILE_DIVIDER, 24);

    {
        static const char * const ft[4] = {
            "8-AIM  2X:DASH  DN:DUCK",
            "A:JUMP  B:SHOOT / CATCH",
            "DN+A:DROP   START:PAUSE",
            "B/SELECT: BACK TO TITLE"
        };
        for (i = 0; i < 4; i++) put_str(4, (unsigned char)(24 + i), ft[i]);
    }

    /* Attributes: Pal 0 for Torii/Lantern/Title, Pal 3 gold for menu & controls */
    for (i = 0; i < 64; i++) attr[i] = 0xFF; /* Pal 3 default */
    /* Rows 0..7 (attr 0..15): Pal 0 warm vermilion/cream */
    for (i = 0; i < 16; i++) attr[i] = 0x00;
    vram_adr(0x23C0);
    vram_write(attr, 64);
}

static const unsigned char menu_cur_rows[12] = {9, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 22};

static unsigned char menu_cur_row(unsigned char c) {
    if (game_mode == MODE_ADVENTURE) {
        if (c == 5)  return 11;
        if (c == 10) return 14;
        return 17;
    }
    return menu_cur_rows[c];
}

void update_menu_cursor_b0(unsigned char cursor) {
    unsigned char i;
    if (game_mode == MODE_ADVENTURE) {
        vram_adr(NTADR_A(6, menu_cur_row(cursor)));
        vram_put(TILE_CURSOR);
        return;
    }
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
        adr = NTADR_A(6, menu_cur_row(old_cur));
        buf[pos++] = (unsigned char)(adr >> 8);
        buf[pos++] = (unsigned char)(adr & 0xFF);
        buf[pos++] = TILE_EMPTY;

        adr = NTADR_A(6, menu_cur_row(new_cur));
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
            if (game_mode == MODE_ADVENTURE) {
                char stg[13];
                fmt_adv_stage(stg);
                adr = NTADR_A(16, menu_cur_row(5));
                buf[pos++] = (unsigned char)(adr >> 8) | NT_UPD_HORZ;
                buf[pos++] = (unsigned char)(adr & 0xFF);
                buf[pos++] = 12;
                for (len = 0; len < 12; len++) buf[pos++] = (unsigned char)stg[len];
                buf[pos] = NT_UPD_EOF;
                return;
            }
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
        adr = NTADR_A(16, menu_cur_row(new_cur));
        buf[pos++] = (unsigned char)(adr >> 8) | NT_UPD_HORZ;
        buf[pos++] = (unsigned char)(adr & 0xFF);
        buf[pos++] = len;
        while (len--) {
            buf[pos++] = (unsigned char)*s++;
        }
    }

    buf[pos] = NT_UPD_EOF;
}

unsigned char handle_menu_b0(unsigned char *buf) {
    unsigned char trig = pad_trig[0];
    unsigned char old_cursor = menu_cursor;
    unsigned char opt_changed = 0;

    if (trig & (PAD_B | PAD_SELECT)) {
        sfx_trigger_b0(SFX_MENU);
        return 2;
    }

    if (trig & PAD_UP) {
        if (game_mode == MODE_ADVENTURE) {
            menu_cursor = (menu_cursor == 5) ? 11 : ((menu_cursor == 10) ? 5 : 10);
        } else if (game_mode == MODE_TRIALS && menu_cursor == 5) {
            menu_cursor = 0;
        } else {
            menu_cursor = (menu_cursor == 0) ? 11 : (menu_cursor - 1);
        }
        sfx_trigger_b0(SFX_MENU);
    } else if (trig & PAD_DOWN) {
        if (game_mode == MODE_ADVENTURE) {
            menu_cursor = (menu_cursor == 5) ? 10 : ((menu_cursor == 10) ? 11 : 5);
        } else if (game_mode == MODE_TRIALS && menu_cursor == 0) {
            menu_cursor = 5;
        } else {
            menu_cursor = (menu_cursor == 11) ? 0 : (menu_cursor + 1);
        }
        sfx_trigger_b0(SFX_MENU);
    }

    if ((trig & (PAD_LEFT | PAD_RIGHT)) && menu_cursor < 11) {
        signed char d = (trig & PAD_RIGHT) ? 1 : -1;
        if (menu_cursor == 0) {
            game_mode = (unsigned char)((game_mode + MP_MODE_COUNT + d) % MP_MODE_COUNT);
            mp_mode = game_mode;
        } else if (menu_cursor <= 4) {
            if (game_mode != MODE_TRIALS) {
                slot_cfg[menu_cursor - 1] = (unsigned char)((slot_cfg[menu_cursor - 1] + 3 + d) % 3);
            }
        } else if (menu_cursor == 5) {
            if (game_mode == MODE_ADVENTURE) {
                adv_stage_opt = (unsigned char)((adv_stage_opt + ADV_STAGE_COUNT + d) % ADV_STAGE_COUNT);
            } else {
                arena_opt = (unsigned char)((arena_opt + (ARENA_COUNT + 1) + d) % (ARENA_COUNT + 1));
            }
        } else if (menu_cursor == 6) {
            target_wins = (target_wins == 3) ? 5 : 3;
        } else if (menu_cursor == 7) {
            bot_diff = (unsigned char)((bot_diff + 3 + d) % 3);
        } else if (menu_cursor == 8) {
            turbo_mode = !turbo_mode;
        } else if (menu_cursor == 9) {
            variant_mode = (unsigned char)((variant_mode + VAR_COUNT + d) % VAR_COUNT);
        } else {
            music_on = !music_on;
            if (music_on) bgm_start_b0(BGM_TITLE);
            else bgm_stop_b0();
        }
        opt_changed = 1;
        sfx_trigger_b0(SFX_MENU);
    }

    if ((trig & PAD_START) || ((trig & PAD_A) && menu_cursor == 11)) {
        sfx_trigger_b0(SFX_ACCEPT);
        return 1;
    }

    if (menu_cursor != old_cursor || opt_changed) {
        build_menu_vram_update_b0(buf, old_cursor, menu_cursor, opt_changed);
        set_vram_update(buf);
    }
    return 0;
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

static void draw_box_b0(unsigned char x, unsigned char y0, unsigned char y1, unsigned char w) {
    unsigned char i;
    for (i = y0; i <= y1; i++) {
        vram_adr(NTADR_A(x, i));
        vram_fill((i == y0 || i == y1) ? TILE_DIVIDER : TILE_EMPTY, w);
    }
}

void draw_banner_b0(const char *line1, const char *line2) {
    unsigned char len1 = slen(line1), len2 = slen(line2);
    draw_box_b0(4, 12, 16, 24);
    if (len1 > 0) put_str((32 - len1) >> 1, 13, line1);
    if (len2 > 0) put_str((32 - len2) >> 1, 15, line2);
}

void draw_award_banner_b0(const char *line1, const char *line2, const char *line3) {
    unsigned char l1 = slen(line1), l2 = slen(line2), l3 = slen(line3);
    draw_box_b0(3, 11, 17, 26);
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
