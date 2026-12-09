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
#include "sfx.h"
/* Collision-class LUT shared with crt0's flat asm table (generated). Lives in
   fixed RODATA so the tall lookup below needs no banked data. */
#include "adv_col_lut.h"
/* Shared tall-collision body: same source as BANK5's fast_adv_col_tall, so
   the two copies cannot drift. */
#include "adv_tall_lookup.h"

/* Tall collision, computed inline (no bank switch: WRAM/ZP only, saves two
   MMC1 switches per query; the player alone makes ~10/frame).
   Same-bank BANK5 actors still call fast_adv_col_tall directly. */
/* Flat collision intentionally keeps its two MMC1 switches instead of a
   fixed-bank duplicate: fast_adv_col + its LUT are ~150 bytes and fixed
   PRG3 has 364 bytes free (`make size`), so inlining the flat path would
   spend nearly half the remaining headroom. The switches stay inside the
   shipped frame budget (the worst-case flat storm check passes). */
unsigned char bank_adv_col(unsigned int wx, unsigned int wy, unsigned char tall) {
    unsigned char c, back;
    if (tall) return adv_tall_col_lookup(wx, wy);
    /* The flat asm fast path takes wy via zp_sy/zp_st (__fastcall__ ABI),
       so the wrapper must stage it -- same as the BANK1 macro in
       adv_common.h does before calling fast_adv_col directly. */
    zp_sy = (unsigned char)wy;
    zp_st = (unsigned char)(wy >> 8);
    back = mmc1_bank;
    mmc1_set_bank(1);          /* flat collision is the crt0 fast path */
    c = fast_adv_col(wx);
    mmc1_set_bank(back);
    return c;
}

/* BANK5 gated scroll store (tall PLAY only; banners/menus use scroll()
   directly from fixed code). Lives in BANK5 (free space); the fixed
   caller only pays the switch pair on round-in/unpause transitions. */
void bank_tall_scroll(void) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(5);
    tall_store_scroll_b5();
    mmc1_set_bank(back);
}

/* BANK5 adventure actors: enemies, hazards, pickups, boss AI. */
void bank_adv_actors(void) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(5);
    adv_step_enemies_boss_b5();
    mmc1_set_bank(back);
}

/* BANK5 combined work: actors + optional tall streamer in one switch pair.
   adv_step_b1 calls actors every frame and the streamer when vram_ok; doing
   both under one BANK5 mapping saves a full switch pair (~200+ cycles) per
   scrolling frame. Returns updated vpos (unchanged when nothing emitted).
   Stores the gated scroll last (same mapping, no extra switch): it must be
   stored every logic frame so a mid-logic NMI applies complete values. */
unsigned char bank_adv_work(unsigned char *vbuf, unsigned char pos, unsigned char do_stream) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(5);
    adv_step_enemies_boss_b5();
    if (do_stream) pos = tall_stream_b5(vbuf, pos);
    tall_store_scroll_b5();
    mmc1_set_bank(back);
    return pos;
}

/* BANK1 adventure sprite HUD (tall stages). */
void bank_adv_hud(void) {
    unsigned char back = mmc1_bank;
    mmc1_set_bank(1);
    adv_draw_hud_b1();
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

/* BANK0 SFX trigger, returning to the caller's bank. Same per-frame gate
   as play_sfx_b1 (see main.c): burst STICK/BREAK from one arrow pass share
   one switch pair instead of up to eight. */
void bank_sfx(unsigned char id) {
    unsigned char back;
    if (id != SFX_WIN && id != SFX_DEATH && id != SFX_HURT && id != SFX_OVERTIME) {
        if (sfx_gate_frame == frame_cnt) return;
        sfx_gate_frame = frame_cnt;
    }
    back = mmc1_bank;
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
