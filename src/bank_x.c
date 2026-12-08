/* Fixed-bank ($C000) cross-bank entry points.
 *
 * Switching a 16K PRG bank at $8000-$BFFF only works when the instruction
 * after the restore is fetched from a page that did not change -- i.e. the
 * fixed bank. A banked module that calls mmc1_set_bank() to come back to its
 * own bank keeps executing whatever the *newly mapped* bank holds at that
 * address. Every cross-bank call therefore goes through a thin wrapper here,
 * which switches, calls into the banked target, and switches back. The
 * callee's rts returns here, so the restore always lands in stable code.
 *
 * The restore target comes from crt0's `mmc1_bank` shadow (updated by every
 * mmc1_set_bank), so callers no longer pass a `back` byte and cannot pass the
 * wrong one. Nested switches (BANK5 -> BANK1 -> BANK0) restore correctly too.
 *
 * adv_decode.c (RLE unpack) is the same pattern for BANK4.
 */
#include "game.h"
/* Collision-class LUT shared with crt0's flat asm table (generated). Lives in
   fixed RODATA so the tall lookup below needs no banked data. */
#include "adv_col_lut.h"

/* Tall collision, computed inline (fast_adv_col_tall expects wy in zp_sy/zp_st). */
unsigned char bank_adv_col(unsigned int wx, unsigned int wy, unsigned char tall) {
    unsigned char c, back;
    zp_sy = (unsigned char)wy;
    zp_st = (unsigned char)(wy >> 8);
    if (tall) {
        /* Inline: the tall lookup touches only WRAM (arena_map, adv_c_*)
           and zero page, so no bank switch is needed at all (saves two
           MMC1 switches per query; the player alone makes ~10/frame).
           Same-bank BANK5 actors still call fast_adv_col_tall directly. */
        unsigned char r, t;
        c = (unsigned char)(wx >> 3);
        if (c >= adv_c_cols) return COL_SOLID;
        if (adv_c_lock && c < adv_c_bcol) return COL_SOLID;
        if (wy < ARENA_Y_TOP) return COL_EMPTY;
        r = (unsigned char)((wy - ARENA_Y_TOP) >> 3);
        if (r >= adv_c_rows) return COL_EMPTY;
        t = arena_map[((unsigned int)r << 6) + c];
        if ((t & 0xF0) != 0x10) return COL_EMPTY;
        return adv_col_lut_class[t & 0x0F];
    }
    back = mmc1_bank;
    mmc1_set_bank(1);          /* flat collision is the crt0 fast path */
    c = fast_adv_col(wx);
    mmc1_set_bank(back);
    return c;
}

/* BANK5 tall VRAM streamer: one pending row or column per frame. */
unsigned char bank_tall_stream(unsigned char *vbuf, unsigned char pos) {
    unsigned char r, back = mmc1_bank;
    mmc1_set_bank(5);
    r = tall_stream_b5(vbuf, pos);
    mmc1_set_bank(back);
    return r;
}

/* BANK5 adventure actors: enemies, hazards, pickups, boss AI. */
void bank_adv_actors(void) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(5);
    adv_step_enemies_boss_b5();
    mmc1_set_bank(back);
}

/* BANK1 player damage (owned by the bank-1 adventure state machine). */
void bank_hurt_player(unsigned char is_pit) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(1);
    adv_hurt_player_b1(is_pit);
    mmc1_set_bank(back);
}

/* BANK1 arrow spawn (quiver recycling lives with the player). */
unsigned char bank_fire_arrow(unsigned char owner, unsigned int wx, unsigned int wy,
                              unsigned char dir, unsigned char kind) {
    unsigned char r, back = mmc1_bank;
    mmc1_set_bank(1);
    r = adv_fire_arrow_b1(owner, wx, wy, dir, kind);
    mmc1_set_bank(back);
    return r;
}

/* BANK0 SFX trigger, returning to the caller's bank. */
void bank_sfx(unsigned char id) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(0);
    sfx_trigger_b0(id);
    mmc1_set_bank(back);
}

/* BANK6 CPU bot. */
void bank_bot_update(void) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(6);
    bot_update_all_b6();
    mmc1_set_bank(back);
}

/* BANK3 arenas (maps + labels); callers are in the fixed bank / BANK0. */
void bank_arena_load(unsigned char idx) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(3);
    load_arena_b3(idx);
    mmc1_set_bank(back);
}

void bank_arena_restore(unsigned char idx) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(3);
    restore_banner_area_b3(idx);
    mmc1_set_bank(back);
}

void bank_arena_name(unsigned char idx, char *out, unsigned char max) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(3);
    arena_name_b3(idx, out, max);
    mmc1_set_bank(back);
}

void bank_arena_label(unsigned char idx, char *out, unsigned char max) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(3);
    arena_menu_label_b3(idx, out, max);
    mmc1_set_bank(back);
}
