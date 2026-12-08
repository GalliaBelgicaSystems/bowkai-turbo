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
 * adv_decode.c (RLE unpack) is the same pattern for BANK4.
 */
#include "game.h"

/* BANK5 tall collision (fast_adv_col_tall expects wy in zp_sy/zp_st). */
unsigned char bank_adv_col(unsigned char back, unsigned int wx, unsigned int wy, unsigned char tall) {
    unsigned char c;
    zp_sy = (unsigned char)wy;
    zp_st = (unsigned char)(wy >> 8);
    if (tall) {
        mmc1_set_bank(5);
        c = fast_adv_col_tall(wx);
    } else {
        mmc1_set_bank(1);          /* flat collision is the crt0 fast path */
        c = fast_adv_col(wx);
    }
    mmc1_set_bank(back);
    return c;
}

/* BANK5 tall VRAM streamer: one pending row or column per frame. */
unsigned char bank_tall_stream(unsigned char back, unsigned char *vbuf, unsigned char pos) {
    unsigned char r;
    mmc1_set_bank(5);
    r = tall_stream_b5(vbuf, pos);
    mmc1_set_bank(back);
    return r;
}

/* BANK5 adventure actors: enemies, hazards, pickups, boss AI. */
void bank_adv_actors(unsigned char back) {
    mmc1_set_bank(5);
    adv_step_enemies_boss_b5();
    mmc1_set_bank(back);
}

/* BANK1 player damage (owned by the bank-1 adventure state machine). */
void bank_hurt_player(unsigned char back, unsigned char is_pit) {
    mmc1_set_bank(1);
    adv_hurt_player_b1(is_pit);
    mmc1_set_bank(back);
}

/* BANK1 arrow spawn (quiver recycling lives with the player). */
unsigned char bank_fire_arrow(unsigned char back, unsigned char owner, unsigned int wx, unsigned int wy,
                              unsigned char dir, unsigned char kind) {
    unsigned char r;
    mmc1_set_bank(1);
    r = adv_fire_arrow_b1(owner, wx, wy, dir, kind);
    mmc1_set_bank(back);
    return r;
}

/* BANK0 SFX trigger, returning to the caller's bank. */
void bank_sfx(unsigned char back, unsigned char id) {
    mmc1_set_bank(0);
    sfx_trigger_b0(id);
    mmc1_set_bank(back);
}

/* BANK6 CPU bot. */
void bank_bot_update(unsigned char back) {
    mmc1_set_bank(6);
    bot_update_all_b6();
    mmc1_set_bank(back);
}

/* BANK3 arenas (maps + labels); callers are in the fixed bank / BANK0. */
void bank_arena_load(unsigned char idx) {
    mmc1_set_bank(3);
    load_arena_b3(idx);
    mmc1_set_bank(0);
}

void bank_arena_restore(unsigned char idx) {
    mmc1_set_bank(3);
    restore_banner_area_b3(idx);
    mmc1_set_bank(0);
}

void bank_arena_name(unsigned char idx, char *out, unsigned char max) {
    mmc1_set_bank(3);
    arena_name_b3(idx, out, max);
    mmc1_set_bank(0);
}

void bank_arena_label(unsigned char idx, char *out, unsigned char max) {
    mmc1_set_bank(3);
    arena_menu_label_b3(idx, out, max);
    mmc1_set_bank(0);
}
