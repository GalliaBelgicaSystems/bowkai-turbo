#include "game.h"
#include "sfx.h"
#include "splash_logo_map.h"

unsigned char adv_boss_rush;
unsigned char adv_hero;

static const unsigned char adv_hero_trav[4] = { 13, 21, 22, 23 };

static const char *hero_label(unsigned char h) {
    if (h == 1) return "SAMURAI ";
    if (h == 2) return "NINJA   ";
    if (h == 3) return "ASHIGARU";
    return "BOWKAI  ";
}

static void put_str(unsigned char x, unsigned char y, const char *s) {
    vram_adr(((y & 0x80) ? 0x2800U : NAMETABLE_A) + (((unsigned int)(y & 0x7F)) << 5) + x);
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
    unsigned char i, n = (unsigned char)(adv_stage_opt + 1);
    for (i = 0; i < 6; i++) dst[i] = "STAGE "[i];
    if (n >= 10) {
        dst[6] = '1';
        dst[7] = (unsigned char)('0' + (n - 10));
        for (i = 8; i < 12; i++) dst[i] = TILE_EMPTY;
    } else {
        dst[6] = (unsigned char)('0' + n);
        for (i = 7; i < 12; i++) dst[i] = TILE_EMPTY;
    }
    dst[12] = '\0';
}

/* Arena labels live in BANK3; copy one out while that bank is mapped.
   Two rotating slots so two labels in one expression never alias. */
static char arena_lbl[2][13];
static unsigned char arena_lbl_next;
static const char *arena_opt_label(unsigned char a) {
    char *slot = arena_lbl[arena_lbl_next];
    arena_lbl_next ^= 1;
    bank_arena_label(a, slot, sizeof(arena_lbl[0]));
    return slot;
}

void draw_splash_screen_b0(void) {
    unsigned char r;
    MMC1_SET_CHR0(0);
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

void build_title_cur_b0(unsigned char *buf, unsigned char sel) {
    /* NTADR_A(7,14)=$21C7, NTADR_A(7,16)=$2207, NTADR_A(7,18)=$2247 */
    buf[0] = 0x21; buf[1] = 0xC7; buf[2] = (sel == 0) ? TILE_CURSOR : TILE_EMPTY;
    buf[3] = 0x22; buf[4] = 0x07; buf[5] = (sel == 1) ? TILE_CURSOR : TILE_EMPTY;
    buf[6] = 0x22; buf[7] = 0x47; buf[8] = (sel == 2) ? TILE_CURSOR : TILE_EMPTY;
    buf[9] = NT_UPD_EOF;
}

void draw_menu_screen_b0(void) {
    unsigned char i;

    MMC1_SET_CHR0(0);
    draw_torii_header();

    put_str(8, 4,  "B  O  W  K  A  I");
    put_str(6, 6,  (game_mode == MODE_ADVENTURE) ? "  ADVENTURE MODE  " : "MULTIPLAYER  SETUP");

    vram_adr(NTADR_A(4, 7));
    vram_fill(TILE_DIVIDER, 24);

    if (game_mode == MODE_ADVENTURE) {
        char stg[13];
        mmc1_set_chr1(adv_hero_trav[adv_hero & 3]);
        fmt_adv_stage(stg);
        put_str(8, 9,  "HERO     :");
        put_str(19, 9,  hero_label(adv_hero));
        put_str(8, 11, "STAGE    :");
        put_str(19, 11, stg);
        put_str(8, 13, "GODMODE  :");
        put_str(19, 13, adv_godmode ? "YES" : "NO ");
        put_str(8, 15, "BOSS RUSH:");
        put_str(19, 15, adv_boss_rush ? "YES" : "NO ");
        put_str(8, 17, "MUSIC    :");
        put_str(19, 17, music_on ? "ON " : "OFF");
        put_str(8, 19, "START QUEST!");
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

    /* Attributes: Pal 0 for Torii/Lantern/Title (rows 0..7), Pal 3 gold for menu & controls */
    vram_adr(0x23C0);
    vram_fill(0x00, 16);
    vram_fill(0xFF, 48);
}

static const unsigned char menu_cur_rows[12] = {9, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 22};

static unsigned char menu_cur_row(unsigned char c) {
    if (game_mode == MODE_ADVENTURE) {
        if (c == 8)  return 9;
        if (c == 5)  return 11;
        if (c == 6)  return 13;
        if (c == 7)  return 15;
        if (c == 10) return 17;
        return 19;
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
                adr = NTADR_A(19, menu_cur_row(5));
                buf[pos++] = (unsigned char)(adr >> 8) | NT_UPD_HORZ;
                buf[pos++] = (unsigned char)(adr & 0xFF);
                buf[pos++] = 8;
                for (len = 0; len < 8; len++) buf[pos++] = (unsigned char)stg[len];
                buf[pos] = NT_UPD_EOF;
                return;
            }
            s = arena_opt_label(arena_opt);
            len = 12;
        } else if (new_cur == 6) {
            if (game_mode == MODE_ADVENTURE) {
                s = adv_godmode ? "YES" : "NO ";
                len = 3;
            } else {
                s = (target_wins == 5) ? "FIRST TO 5" : "FIRST TO 3";
                len = 10;
            }
        } else if (new_cur == 7) {
            if (game_mode == MODE_ADVENTURE) {
                s = adv_boss_rush ? "YES" : "NO ";
                len = 3;
            } else {
                s = bot_diff_label(bot_diff);
                len = 6;
            }
        } else if (new_cur == 8) {
            if (game_mode == MODE_ADVENTURE) {
                s = hero_label(adv_hero);
                len = 8;
            } else {
                s = turbo_mode ? "TURBO " : "NORMAL";
                len = 6;
            }
        } else if (new_cur == 9) {
            s = variant_label(variant_mode);
            len = 9;
        } else {
            s = music_on ? "ON " : "OFF";
            len = 3;
        }
        adr = NTADR_A((game_mode == MODE_ADVENTURE) ? 19 : 16, menu_cur_row(new_cur));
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
            if (menu_cursor == 8) menu_cursor = 11;
            else if (menu_cursor == 5) menu_cursor = 8;
            else if (menu_cursor == 6) menu_cursor = 5;
            else if (menu_cursor == 7) menu_cursor = 6;
            else if (menu_cursor == 10) menu_cursor = 7;
            else menu_cursor = 10;
        } else if (game_mode == MODE_TRIALS && menu_cursor == 5) {
            menu_cursor = 0;
        } else {
            menu_cursor = (menu_cursor == 0) ? 11 : (menu_cursor - 1);
        }
        sfx_trigger_b0(SFX_MENU);
    } else if (trig & PAD_DOWN) {
        if (game_mode == MODE_ADVENTURE) {
            if (menu_cursor == 8) menu_cursor = 5;
            else if (menu_cursor == 5) menu_cursor = 6;
            else if (menu_cursor == 6) menu_cursor = 7;
            else if (menu_cursor == 7) menu_cursor = 10;
            else if (menu_cursor == 10) menu_cursor = 11;
            else menu_cursor = 8;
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
            if (game_mode == MODE_ADVENTURE) {
                adv_godmode = !adv_godmode;
            } else {
                target_wins = (target_wins == 3) ? 5 : 3;
            }
        } else if (menu_cursor == 7) {
            if (game_mode == MODE_ADVENTURE) {
                adv_boss_rush = !adv_boss_rush;
            } else {
                bot_diff = (unsigned char)((bot_diff + 3 + d) % 3);
            }
        } else if (menu_cursor == 8) {
            if (game_mode == MODE_ADVENTURE) {
                adv_hero = (unsigned char)((adv_hero + 4 + d) & 3);
                mmc1_set_chr1(adv_hero_trav[adv_hero]);
            } else {
                turbo_mode = !turbo_mode;
            }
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
    if (game_mode == MODE_ADVENTURE && (adv_custom_chr & 2)) {
        /* 2-Row Solid Midnight-Black HUD (Pal 0: bar + pure white text + accent pips) for ALL levels!
           Flat stages live at NAMETABLE_A ($2000); Tall stages live at NAMETABLE_C ($2800, 4-screen MMC3).
           Row 0 = solid midnight overscan, Row 1 = LIFE / STAGE / BOSS, Row 2 = ARROWS / SPEC / TURBO. */
        unsigned char hy = (adv.rows > 26) ? 0x80 : 0x00;
        vram_adr(hy ? 0x2800U : NAMETABLE_A);
        vram_fill(' ', 96);
        if (hy) {
            vram_adr(0x2BC0U);
            vram_fill(0x00, 8);
        }
        put_str(1, (unsigned char)(hy | 1), "LIFE:");
        for (i = 0; i < ADV_MAX_HP; i++) vram_put(TILE_HEART_FULL);
        put_str(11, (unsigned char)(hy | 1), "STAGE ");
        {
            unsigned char sn = (unsigned char)(adv.stage + 1);
            if (sn >= 10) {
                vram_put('1');
                vram_put((unsigned char)('0' + (sn - 10)));
            } else {
                vram_put((unsigned char)('0' + sn));
            }
            vram_put('-');
            vram_put((unsigned char)((adv.has_portal || adv.stage == 0) ? '1' : '2'));
        }
        if (adv.boss_lock && adv.boss_max_hp > 0) {
            zp_tmp = (adv.boss_max_hp > 8) ? (unsigned char)((adv.boss_max_hp + 1) >> 1) : adv.boss_max_hp;
            zp_i = (adv.boss_max_hp > 8) ? (unsigned char)((adv.boss_hp + 1) >> 1) : adv.boss_hp;
            put_str(22, (unsigned char)(hy | 1), "B:");
            for (i = 0; i < zp_tmp; i++) {
                vram_put((i < zp_i) ? TILE_HEART_FULL : TILE_HEART_NONE);
            }
        }
        put_str(1, (unsigned char)(hy | 2), "ARROWS:");
        for (i = 0; i < MAX_AMMO; i++) vram_put(TILE_AMMO_FULL);
        put_str(12, (unsigned char)(hy | 2), "NORMAL      ");
        put_str(25, (unsigned char)(hy | 2), turbo_mode ? "TURBO " : "BOWKAI");
        return;
    }

    /* Clear top 3 rows (rows 0..2); row 0 is NTSC overscan, row 1 is HUD, row 2 is divider */
    vram_adr(NAMETABLE_A);
    vram_fill(TILE_EMPTY, 96);

    if (game_mode == MODE_ADVENTURE) {
        put_str(0, 1, "P1");
        for (i = 0; i < ADV_MAX_HP; i++) vram_put(TILE_HEART_FULL);
        vram_put(TILE_EMPTY);
        for (i = 0; i < MAX_AMMO; i++) vram_put(TILE_AMMO_FULL);
        if (adv.boss_lock && adv.boss_max_hp > 0) {
            put_str(10, 1, "NORMAL  ");
            put_str(20, 1, "B:");
            for (i = 0; i < adv.boss_max_hp; i++) {
                vram_put((i < adv.boss_hp) ? TILE_HEART_FULL : TILE_HEART_NONE);
            }
        } else {
            put_str(11, 1, "STG ");
            {
                /* Two digits: the campaign runs to stage 12. */
                unsigned char sn = (unsigned char)(adv.stage + 1);
                if (sn >= 10) {
                    vram_put('1');
                    vram_put((unsigned char)('0' + (sn - 10)));
                } else {
                    vram_put((unsigned char)('0' + sn));
                }
            }
            put_str(18, 1, "NORMAL");
        }
    } else if (game_mode == MODE_TRIALS) {
        put_str(0, 1, "P1");
        vram_put(TILE_STAR_FULL);
        put_str(9, 1, "TRIALS  TGT:6  T:00");
    } else if (game_mode == MODE_RANGE) {
        put_str(0, 1, "P1");
        vram_put(TILE_STAR_FULL);
        put_str(8, 1, "RANGE:NORMAL  TGT:6");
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
    audio_pump_fixed();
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

/* Tall banners draw at the scrolled-view origin (columns may span the A/B
   seam, rows wrap mod 30 like the streamer); flat banners keep the fixed
   NT_A layout. The % 30 must match the nametable cycle: & 31 misplaces rows
   30-31 into the attribute table and shifts everything above. */
static void put_tall_b0(unsigned char x, unsigned char y, unsigned char t) {
    unsigned int cw = ((unsigned int)(adv.cam_x >> 3)) + x;
    unsigned char r0 = (adv.cam_y >= ARENA_Y_TOP) ? (unsigned char)((adv.cam_y - ARENA_Y_TOP) >> 3) : 0;
    unsigned int rw = ((unsigned int)(r0 + ARENA_ROW_OFF + y)) % 30;
    unsigned int base = (cw & 32) ? NAMETABLE_B : NAMETABLE_A;
    audio_pump_fixed();
    vram_adr(base + (rw << 5) + (cw & 31));
    vram_put(t);
}
static void draw_box_tall_b0(unsigned char x, unsigned char y0, unsigned char y1, unsigned char w) {
    unsigned char ix, iy;
    for (iy = y0; iy <= y1; iy++)
        for (ix = 0; ix < w; ix++)
            put_tall_b0((unsigned char)(x + ix), iy, (iy == y0 || iy == y1) ? TILE_DIVIDER : TILE_EMPTY);
}
static void put_str_tall_b0(unsigned char x, unsigned char y, const char *s) {
    while (*s) put_tall_b0(x++, y, (unsigned char)*s++);
}
static unsigned char adv_tall_view_b0(void) {
    return (game_mode == MODE_ADVENTURE && adv.rows > 26);
}

/* Per-stage Adventure biome palettes (Option 3A: balanced medium-bright skies per biome):
   Pal 0 = Wood/Pagoda/Shrine/Sakura, Pal 1 = Ground/Forest/Snow, Pal 2 = Mt.Fuji/Clouds/Mountains, Pal 3 = HUD/Gold/Lanterns */
static const unsigned char adv_bg_pals[ADV_STAGE_COUNT][16] = {
    {   /* Stage 1: Sakura Countryside (azure sky 0x21; Pal0 sakura/wood, Pal1 grass/dirt, Pal2 Fuji/water, Pal3 HUD/flowers) */
        0x21, 0x07, 0x16, 0x35,
        0x21, 0x07, 0x17, 0x2A,
        0x21, 0x01, 0x11, 0x30,
        0x21, 0x0F, 0x27, 0x30
    },
    {   /* Stage 2: Bamboo Hills & Village Outskirts (highland sky 0x22; Pal0 wood/ladder/hut, Pal1 stone/iron, Pal2 bamboo/hills, Pal3 HUD) */
        0x22, 0x07, 0x17, 0x27,
        0x22, 0x00, 0x10, 0x20,
        0x22, 0x09, 0x1A, 0x2A,
        0x22, 0x0F, 0x27, 0x30
    },
    {   /* Stage 3: Mountain Shrine & Temple Grounds (misty mountain sky 0x11; Pal0 torii/shoji, Pal1 stone, Pal2 Fuji/roof/trap, Pal3 HUD) */
        0x11, 0x07, 0x16, 0x37,
        0x11, 0x00, 0x10, 0x20,
        0x11, 0x01, 0x1C, 0x30,
        0x11, 0x0F, 0x27, 0x30
    },
    {   /* Stage 4: Ice Biome I — Arctic Indigo Dusk (sky 0x02; Pal0=HUD/Alps/lake/frosted Sakura, Pal1=snow+teal crystal+light-blue slippery ice, Pal2=8x16 crimson spikes & springs, Pal3=frosty Stage 1-3 bricks/1-way decks/crumble/ladders) */
        0x02, 0x01, 0x21, 0x30,
        0x02, 0x21, 0x1C, 0x30,
        0x02, 0x0F, 0x16, 0x30,
        0x02, 0x0F, 0x21, 0x30
    },
    {   /* Stage 5: Ice Biome II — Glacial Winter Day (sky 0x11; Pal0=HUD/Alps/lake/pines/frosted Sakura, Pal1=snow+teal crystal+light-blue slippery ice, Pal2=8x16 crimson spikes & springs, Pal3=frosty Stage 1-3 bricks/1-way decks/crumble/ladders) */
        0x11, 0x01, 0x21, 0x30,
        0x11, 0x21, 0x1C, 0x30,
        0x11, 0x0F, 0x16, 0x30,
        0x11, 0x0F, 0x21, 0x30
    },
    {   /* Stage 6: Ice Biome III — High Alpine Snow Sky (sky 0x21; Pal0=Alps/clouds/frosted Sakura w/ 0x11 shadow, Pal1=snow+teal crystal+alpine-blue slippery ice, Pal2=8x16 crimson spikes & springs, Pal3=frosty Stage 1-3 bricks/1-way decks/crumble/ladders w/ 0x11 alpine frost) */
        0x21, 0x01, 0x11, 0x30,
        0x21, 0x11, 0x1C, 0x30,
        0x21, 0x0F, 0x16, 0x30,
        0x21, 0x0F, 0x11, 0x30
    },
    {   /* Stage 7: Hell Biome I — Blood-Sky Caldera (sky 0x06; Pal0=HUD/iron bridges/crates, Pal1=lava-obsidian/volcanoes/burning villages/fire tree, Pal2=ash clouds/scorched thorn forest/smoke, Pal3=boiling lava hazard/brimstone crumble/spring/Torii) */
        0x06, 0x0F, 0x10, 0x30,
        0x06, 0x0F, 0x16, 0x27,
        0x06, 0x0F, 0x07, 0x17,
        0x06, 0x16, 0x27, 0x38
    },
    {   /* Stage 8: Hell Biome II — Crimson Magma Keep (sky 0x06; Hell 4-palette architecture; switches to night palettes on Yamata-no-Orochi lock) */
        0x06, 0x0F, 0x10, 0x30,
        0x06, 0x0F, 0x16, 0x27,
        0x06, 0x0F, 0x07, 0x17,
        0x06, 0x16, 0x27, 0x38
    },
    {   /* Stage 9: Hell Biome III — Blood-Sky Inferno Pagoda (sky 0x06; Hell 4-palette architecture) */
        0x06, 0x0F, 0x10, 0x30,
        0x06, 0x0F, 0x16, 0x27,
        0x06, 0x0F, 0x07, 0x17,
        0x06, 0x16, 0x27, 0x38
    },
    {   /* Stage 10: Heaven / Paradise I — Lotus Gardens (radiant azure sky 0x21; Pal0=HUD/sky clouds/waterfall/crystal spikes, Pal1=gilded white marble/palace/gates/mountains/rainbow, Pal2=Golden-Fruit tree/vine Torii/floating pagoda islands/spring, Pal3=2-tone emerald Eden flower bushes/ladders) */
        0x21, 0x0F, 0x2C, 0x30,
        0x21, 0x27, 0x38, 0x30,
        0x21, 0x1A, 0x27, 0x30,
        0x21, 0x0A, 0x2A, 0x30
    },
    {   /* Stage 11: Heaven / Paradise II — Cloud Palace (radiant azure sky 0x21; same 4-palette Heaven architecture) */
        0x21, 0x0F, 0x2C, 0x30,
        0x21, 0x27, 0x38, 0x30,
        0x21, 0x1A, 0x27, 0x30,
        0x21, 0x0A, 0x2A, 0x30
    },
    {   /* Stage 12: Heaven / Paradise III — Sky Ascent Finale (radiant azure sky 0x21; glowing gilded marble, emerald Eden & cyan clouds) */
        0x21, 0x0F, 0x2C, 0x30,
        0x21, 0x27, 0x38, 0x30,
        0x21, 0x1A, 0x27, 0x30,
        0x21, 0x0A, 0x2A, 0x30
    }
};

/* Stage names live in BANK0 with the other menu/banner strings: BANK2's
   rodata is full, and start_round reads the name after mapping bank 0. */
static const char * const adv_stage_names[ADV_STAGE_COUNT] = {
    "TENGU SAKURA VALE",
    "ONI BAMBOO HILLS",
    "TSUCHIGUMO SHRINE",
    "DEMON SPIRE",
    "FROST TEMPLE",
    "SKY SHRINE",
    "TIGER LAIR",
    "CRIMSON KEEP",
    "IRON PAGODA",
    "LOTUS GARDENS",
    "CLOUD PALACE",
    "SKY ASCENT"
};

const char *adv_stage_name_b0(unsigned char stage) {
    if (stage >= ADV_STAGE_COUNT) stage = 0;
    return adv_stage_names[stage];
}

/* biome palette for the stage; copied to RAM because pal_bg() only stores
   the pointer and the NMI handler dereferences it later, by which time the
   caller has mapped another bank (e.g. BANK2 for the view restore). Do NOT
   return the BANK0 table pointer directly: palettes would read from whatever
   bank happens to be mapped at NMI time. */
#define ADV_OV_PALS
#include "adv_overrides.h"

static unsigned char adv_bg_pal_buf[16];
const unsigned char *adv_bg_pal_b0(unsigned char stage) {
    unsigned char i, st, ov;
    const unsigned char *s;
    st = (stage >= ADV_STAGE_COUNT) ? 0 : stage;
    ov = adv_pal_ov_idx[(unsigned char)((st << 1) | (adv.has_portal ? 0 : 1))];
    s = (ov != 0xFF) ? adv_pal_ov_tbl[ov] : adv_bg_pals[st];
    for (i = 0; i < 16; i++) adv_bg_pal_buf[i] = s[i];
    if (adv_boss_rush && !adv.has_portal) {
        if (st == 6) {
            adv_bg_pal_buf[0] = 0x0F;
            adv_bg_pal_buf[13] = 0x07; adv_bg_pal_buf[14] = 0x27; adv_bg_pal_buf[15] = 0x30;
        } else if (st == 7) {
            adv_bg_pal_buf[0] = 0x0F;
            adv_bg_pal_buf[9] = 0x07; adv_bg_pal_buf[10] = 0x16; adv_bg_pal_buf[11] = 0x27;
        }
    }
    return adv_bg_pal_buf;
}

/* Adventure pause/summary banner: draws around the scrolled view. Lives here
   (BANK0, this file) so the fixed bank keeps room for the main loop.
   Callers must have BANK0 mapped (start_round, pause and end-of-round paths
   all establish it explicitly). */
static void adv_put_nt_tile(unsigned char col, unsigned char row, unsigned char tile) {
    unsigned int base = (col & 32) ? NAMETABLE_B : NAMETABLE_A;
    vram_adr(base + ((unsigned int)row << 5) + (col & 31));
    vram_put(tile);
}

static void adv_draw_nt_str(unsigned char c0, unsigned char row, const char *s) {
    unsigned char len = 0, x, i;
    while (s[len]) len++;
    if (!len) return;
    x = (32 - len) >> 1;
    for (i = 0; i < len; i++) {
        adv_put_nt_tile((unsigned char)(c0 + x + i), row, (unsigned char)s[i]);
    }
}

/* Tall banners are view-relative: the box sits 12 rows below the camera row in
   the 30-row NT cycle. Flat banners keep the fixed NT row 12. */
static unsigned char adv_banner_row(unsigned char view_row, unsigned char y) {
    if (adv.rows > 26) return (unsigned char)((view_row + y) % 30);
    return y;
}

void adv_draw_banner_b0(const char *line1, const char *line2) {
    unsigned char c0 = (unsigned char)(adv.cam_x >> 3);
    unsigned char r, i, rr, t;
    unsigned char vr = (adv.rows > 26) ? (unsigned char)(adv.cam_y >> 3) : 0;
    for (rr = 0; rr <= 4; rr++) {
        r = adv_banner_row(vr, (unsigned char)(12 + rr));
        t = (rr == 0 || rr == 4) ? TILE_DIVIDER : TILE_EMPTY;
        for (i = 0; i < 24; i++) {
            adv_put_nt_tile((unsigned char)(c0 + 4 + i), r, t);
        }
    }
    adv_draw_nt_str(c0, adv_banner_row(vr, 13), line1);
    adv_draw_nt_str(c0, adv_banner_row(vr, 15), line2);
}

#pragma bss-name(push, "ADV_BSS")
void draw_pup_dialog_b0(unsigned char pt) {
    static const char * const dlg_name[10] = {
        "MIRROR SHIELD!",
        "TENGU WINGS!",
        "BOMB ARROWS!",
        "BOLT ARROWS!",
        "PRISM ARROWS!",
        "DRILL ARROWS!",
        "BRAMBLE ARROWS!",
        "SHADOW CLOAK!",
        "LIFE HEART!",
        "DASH CRYSTAL!"
    };
    static const char * const dlg_desc[10] = {
        "BLOCKS 1 HIT FROM FOES!",
        "YOU CAN NOW DOUBLE JUMP!",
        "THEY EXPLODE ON IMPACT!",
        "FAST STRAIGHT LIGHTNING!",
        "THEY BOUNCE OFF WALLS!",
        "THEY BORE THROUGH WALLS!",
        "SPROUT THORNS ON IMPACT!",
        "HIDES YOU FROM ENEMIES!",
        "RESTORES 1 LOST HEART!",
        "REFRESHES DASH AND JUMP!"
    };
    unsigned char c0, vr, rr, r, i, dark, fill, ab, x, len;
    const char *nm;
    const char *pfx = "PICKED UP ";
    if (pt < 1 || pt > 10) return;
    c0 = (unsigned char)(adv.cam_x >> 3);
    vr = (adv.rows > 26) ? (unsigned char)(adv.cam_y >> 3) : 0;
    dark = (unsigned char)(adv_custom_chr & 2);
    fill = dark ? ' ' : TILE_EMPTY;
    ab = dark ? 0x00 : 0xFF;

    for (rr = 0; rr <= 7; rr++) {
        r = adv_banner_row(vr, (unsigned char)(10 + rr));
        for (i = 2; i <= 29; i++) {
            unsigned char cc = (unsigned char)(c0 + i);
            adv_put_nt_tile(cc, r, (rr == 0 || rr == 7) ? TILE_DIVIDER : fill);
            if ((i & 1) == 0 || i == 29) {
                vram_adr(((cc & 32) ? 0x27C0 : 0x23C0) + (((unsigned int)r >> 2) << 3) + ((cc & 31) >> 2));
                vram_put(ab);
            }
        }
    }

    nm = dlg_name[pt - 1];
    len = 10;
    for (i = 0; nm[i]; i++) len++;
    x = (unsigned char)((32 - len) >> 1);
    r = adv_banner_row(vr, 12);
    for (i = 0; i < 10; i++) adv_put_nt_tile((unsigned char)(c0 + x++), r, (unsigned char)pfx[i]);
    for (i = 0; nm[i]; i++)  adv_put_nt_tile((unsigned char)(c0 + x++), r, (unsigned char)nm[i]);

    adv_draw_nt_str(c0, adv_banner_row(vr, 14), dlg_desc[pt - 1]);
    adv_draw_nt_str(c0, adv_banner_row(vr, 16),
        (pt >= PUP_BOMB && pt <= PUP_BRAMBLE) ? "SELECT:CYCLE   PRESS A" : "PRESS A OR START");
}
#pragma bss-name(pop)


/* HUD tile refresh: lives here (BANK0) so the fixed bank keeps room. */
static const unsigned char hud_nt_lsb[4] = { 0x23, 0x2B, 0x33, 0x3B };
static const char range_arr_lbl[6][6] = {
    "NORMAL", "BOMB  ", "BOLT  ", "PRISM ", "DRILL ", "BRAMBL"
};

void refresh_hud_vram_b0(void) {
    static unsigned char r_i, r_pos, r_mask, r_am;
    if (!hud_dirty) return;
    r_mask = hud_dirty;
    hud_dirty = 0;
    r_pos = 0;

    if (game_mode == MODE_TRIALS) {
        if (r_mask & 0x41) {
            vram_buf[r_pos++] = 0x20 | NT_UPD_HORZ;
            vram_buf[r_pos++] = 0x23;
            vram_buf[r_pos++] = 4;
            vram_buf[r_pos++] = '0' + trials_rem;
            r_am = p_ammo[0];
            vram_buf[r_pos++] = (r_am > 0) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
            vram_buf[r_pos++] = (r_am > 1) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
            vram_buf[r_pos++] = (r_am > 2) ? TILE_AMMO_FULL : TILE_AMMO_NONE;

            vram_buf[r_pos++] = 0x20;
            vram_buf[r_pos++] = 0x35;
            vram_buf[r_pos++] = '0' + trials_rem;

            vram_buf[r_pos++] = 0x20 | NT_UPD_HORZ;
            vram_buf[r_pos++] = 0x3A;
            vram_buf[r_pos++] = 2;
            vram_buf[r_pos++] = '0' + (trials_sec / 10);
            vram_buf[r_pos++] = '0' + (trials_sec % 10);
        }
    } else if (game_mode == MODE_RANGE) {
        if (r_mask & 0x41) {
            vram_buf[r_pos++] = 0x20 | NT_UPD_HORZ;
            vram_buf[r_pos++] = 0x23;
            vram_buf[r_pos++] = 4;
            vram_buf[r_pos++] = '0' + trials_rem;
            r_am = p_ammo[0];
            vram_buf[r_pos++] = (r_am > 0) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
            vram_buf[r_pos++] = (r_am > 1) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
            vram_buf[r_pos++] = (r_am > 2) ? TILE_AMMO_FULL : TILE_AMMO_NONE;

            r_am = p_arrtype[0];
            if (r_am > 5) r_am = 0;
            vram_buf[r_pos++] = 0x20 | NT_UPD_HORZ;
            vram_buf[r_pos++] = 0x2E; /* col 14, row 1: right after "RANGE:" */
            vram_buf[r_pos++] = 6;
            for (r_i = 0; r_i < 6; r_i++) vram_buf[r_pos++] = (unsigned char)range_arr_lbl[r_am][r_i];

            vram_buf[r_pos++] = 0x20;
            vram_buf[r_pos++] = 0x3A; /* col 26, row 1: TGT digit */
            vram_buf[r_pos++] = '0' + trials_rem;
        }
        if (r_mask & 0x20) {
            /* Restore the 4 destructible cracked blocks in Shooting Range */
            static const unsigned int rc_adr[4] = {
                NTADR_A(10, 17), NTADR_A(10, 18), NTADR_A(21, 17), NTADR_A(21, 18)
            };
            for (r_i = 0; r_i < 4; r_i++) {
                vram_buf[r_pos++] = (unsigned char)(rc_adr[r_i] >> 8);
                vram_buf[r_pos++] = (unsigned char)(rc_adr[r_i] & 0xFF);
                vram_buf[r_pos++] = TILE_CRACKED;
            }
        }
    } else {
        for (r_i = 0; r_i < MAX_PLAYERS; r_i++) {
            if (!(r_mask & (unsigned char)(1 << r_i)) || slot_cfg[r_i] == SLOT_OFF) continue;

            /* Row 1: NTADR_A((i<<3)+3, 1) is always $20xx */
            vram_buf[r_pos++] = 0x20 | NT_UPD_HORZ;
            vram_buf[r_pos++] = hud_nt_lsb[r_i];
            vram_buf[r_pos++] = 4;
            vram_buf[r_pos++] = '0' + p_wins[r_i];
            if (!p_alive[r_i]) {
                vram_buf[r_pos++] = TILE_SKULL;
                vram_buf[r_pos++] = TILE_EMPTY;
                vram_buf[r_pos++] = TILE_EMPTY;
            } else {
                r_am = p_ammo[r_i];
                vram_buf[r_pos++] = (r_am > 0) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
                vram_buf[r_pos++] = (r_am > 1) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
                vram_buf[r_pos++] = (r_am > 2) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
            }
        }
    }

    while (tile_upd_cnt > 0) {
        tile_upd_cnt--;
        vram_buf[r_pos++] = (unsigned char)(tile_upd_adr[tile_upd_cnt] >> 8);
        vram_buf[r_pos++] = (unsigned char)(tile_upd_adr[tile_upd_cnt] & 0xFF);
        vram_buf[r_pos++] = TILE_EMPTY;
    }

    if (r_pos > 0) {
        vram_buf[r_pos] = NT_UPD_EOF;
        set_vram_update(vram_buf);
    }
}

void draw_range_banner_b0(void) {
    draw_banner_b0("SHOOTING RANGE", "PICK ARROWS & SHOOT!");
}

void draw_pause_banner_b0(void) {
    if (game_mode == MODE_ADVENTURE) {
        adv_draw_banner_b0("PAUSED", "START:GO   SELECT:MENU");
    } else if (game_mode == MODE_RANGE) {
        draw_banner_b0("PAUSED", "START:GO  SELECT:TITLE");
    } else {
        draw_banner_b0("PAUSED", "START:GO   SELECT:MENU");
    }
}

void draw_trials_fail_b0(void) {
    draw_banner_b0("TRY AGAIN!", "RETRYING TRIAL...");
}

void draw_banner_b0(const char *line1, const char *line2) {
    unsigned char len1 = slen(line1), len2 = slen(line2);
    if (adv_tall_view_b0()) {
        draw_box_tall_b0(4, 12, 16, 24);
        if (len1 > 0) put_str_tall_b0((32 - len1) >> 1, 13, line1);
        if (len2 > 0) put_str_tall_b0((32 - len2) >> 1, 15, line2);
        return;
    }
    draw_box_b0(4, 12, 16, 24);
    if (len1 > 0) put_str((32 - len1) >> 1, 13, line1);
    if (len2 > 0) put_str((32 - len2) >> 1, 15, line2);
}

void draw_award_banner_b0(const char *line1, const char *line2, const char *line3) {
    unsigned char l1 = slen(line1), l2 = slen(line2), l3 = slen(line3);
    if (adv_tall_view_b0()) {
        draw_box_tall_b0(3, 11, 17, 26);
        if (l1 > 0) put_str_tall_b0((32 - l1) >> 1, 12, line1);
        if (l2 > 0) put_str_tall_b0((32 - l2) >> 1, 14, line2);
        if (l3 > 0) put_str_tall_b0((32 - l3) >> 1, 16, line3);
        return;
    }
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
        p_py[i] = 186;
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
    pup_msg_tmr = 0;
}

unsigned char orochi_ox, orochi_oy, orochi_tx, orochi_ty, orochi_cx, orochi_cy;
unsigned char pup_msg_id, pup_msg_tmr, pup_msg_p;

void build_match_award_b0(char *out) {
    unsigned char i, pid = 0, best_s = 0, best_c = 0, best_k = 0, best_sh = 0;
    unsigned char si = 0, ci = 0, ki = 0, shi = 0;
    const char *tag = "SURVIVOR";
    char *p;
    for (i = 0; i < MAX_PLAYERS; i++) {
        if (!p_active[i]) continue;
        if (stat_catches[i] > best_c) { best_c = stat_catches[i]; ci = i; }
        if (stat_stomps[i] > best_s)  { best_s = stat_stomps[i];  si = i; }
        if (stat_kills[i] > best_k)   { best_k = stat_kills[i];   ki = i; }
        if (stat_shots[i] > best_sh)  { best_sh = stat_shots[i]; shi = i; }
    }
    if (best_s)       { pid = si; tag = "STOMPER"; }
    else if (best_c)  { pid = ci; tag = "CATCH KING"; }
    else if (best_k)  { pid = ki; tag = "SHARPSHOOTER"; }
    else if (best_sh) { pid = shi; tag = "TRIGGER HAPPY"; }
    out[0] = 'P'; out[1] = '1' + pid; out[2] = ':'; out[3] = ' ';
    p = out + 4;
    while (*tag) *p++ = *tag++;
    *p = '\0';
}

void build_adv_award_b0(char *abuf, unsigned char hits, unsigned char s) {
    abuf[0]='H'; abuf[1]='I'; abuf[2]='T'; abuf[3]='S'; abuf[4]=':';
    abuf[5]='0' + (hits / 10);
    abuf[6]='0' + (hits % 10);
    abuf[7]=' '; abuf[8]=' '; abuf[9]='T'; abuf[10]='I'; abuf[11]='M'; abuf[12]='E'; abuf[13]=':';
    abuf[14]='0' + (s / 100);
    abuf[15]='0' + ((s / 10) % 10);
    abuf[16]='0' + (s % 10);
    abuf[17]='S'; abuf[18]='\0';
}
