#include "game.h"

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

static const char *bot_diff_label(unsigned char d) {
    if (d == BOT_EASY) return "EASY  ";
    if (d == BOT_HARD) return "HARD  ";
    return "MEDIUM";
}

static const char *arena_opt_label(unsigned char a) {
    static const char * const labels[7] = {
        "BAMBOO DOJO ",
        "TORII SHRINE",
        "ONI FORTRESS",
        "MISTY PEAKS ",
        "CLOUD TEMPLE",
        "SHADOW KEEP ",
        "CYCLE ALL   "
    };
    return (a < 7) ? labels[a] : labels[6];
}

void draw_title_screen_b0(void) {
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
    put_str(6, 6,  "8-BIT ARCHERY COMBAT");

    vram_adr(NTADR_A(4, 8));
    vram_fill(TILE_DIVIDER, 24);

    /* Menu items (rows 10..17) */
    put_str(8, 10, "P1    :");
    put_str(16, 10, slot_label(slot_cfg[0]));

    put_str(8, 11, "P2    :");
    put_str(16, 11, slot_label(slot_cfg[1]));

    put_str(8, 12, "P3    :");
    put_str(16, 12, slot_label(slot_cfg[2]));

    put_str(8, 13, "P4    :");
    put_str(16, 13, slot_label(slot_cfg[3]));

    put_str(8, 15, "ARENA :");
    put_str(16, 15, arena_opt_label(arena_opt));

    put_str(8, 16, "MATCH :");
    put_str(16, 16, target_wins == 5 ? "FIRST TO 5" : "FIRST TO 3");

    put_str(8, 17, "BOTS  :");
    put_str(16, 17, bot_diff_label(bot_diff));

    put_str(8, 18, "MUSIC :");
    put_str(16, 18, music_on ? "ON " : "OFF");

    put_str(8, 20, "START MATCH!");

    vram_adr(NTADR_A(4, 22));
    vram_fill(TILE_DIVIDER, 24);

    put_str(3, 23, "DPAD:MOVE+8AIM  A:JUMP");
    put_str(3, 24, "B:SHOOT / CATCH ARROWS");
    put_str(3, 25, "DOWN+A:DROP  START:PAUSE");
    put_str(5, 27, "2-4P LOCAL / CPU BOTS");

    /* Attributes: Pal 0 for Torii/Lantern/Title, Pal 3 gold for menu & controls */
    for (i = 0; i < 64; i++) attr[i] = 0xFF; /* Pal 3 default */
    /* Rows 0..7 (attr 0..15): Pal 0 warm vermilion/cream */
    for (i = 0; i < 16; i++) attr[i] = 0x00;
    vram_adr(0x23C0);
    vram_write(attr, 64);
}

static const unsigned char title_cur_rows[9] = {10, 11, 12, 13, 15, 16, 17, 18, 20};

void update_title_cursor_b0(unsigned char cursor) {
    unsigned char i;
    for (i = 0; i < 9; i++) {
        vram_adr(NTADR_A(6, title_cur_rows[i]));
        vram_put(i == cursor ? TILE_CURSOR : TILE_EMPTY);
    }
}

void build_title_vram_update_b0(unsigned char *buf, unsigned char old_cur, unsigned char new_cur, unsigned char opt_changed) {
    unsigned char pos = 0;
    unsigned int adr;
    const char *s;
    unsigned char len;

    if (old_cur != new_cur) {
        adr = NTADR_A(6, title_cur_rows[old_cur]);
        buf[pos++] = (unsigned char)(adr >> 8);
        buf[pos++] = (unsigned char)(adr & 0xFF);
        buf[pos++] = TILE_EMPTY;

        adr = NTADR_A(6, title_cur_rows[new_cur]);
        buf[pos++] = (unsigned char)(adr >> 8);
        buf[pos++] = (unsigned char)(adr & 0xFF);
        buf[pos++] = TILE_CURSOR;
    }

    if (opt_changed && new_cur < 8) {
        if (new_cur < 4) {
            s = slot_label(slot_cfg[new_cur]);
            len = 5;
        } else if (new_cur == 4) {
            s = arena_opt_label(arena_opt);
            len = 12;
        } else if (new_cur == 5) {
            s = (target_wins == 5) ? "FIRST TO 5" : "FIRST TO 3";
            len = 10;
        } else if (new_cur == 6) {
            s = bot_diff_label(bot_diff);
            len = 6;
        } else {
            s = music_on ? "ON " : "OFF";
            len = 3;
        }
        adr = NTADR_A(16, title_cur_rows[new_cur]);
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

    /* Row 2: thin divider */
    vram_adr(NTADR_A(0, 2));
    vram_fill(TILE_DIVIDER, 32);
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
