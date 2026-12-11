/* Tall-map collision lookup: single source shared by BANK5's fast path
   (fast_adv_col_tall in adv_tall_b5.c) and the fixed bank's switch-free
   wrapper (bank_adv_col in bank_x.c).

   Each including translation unit compiles its own private copy (static),
   which is the point: the two banks cannot share one function body without
   a bank switch per query, but the logic must never drift between them.
   Touches WRAM/ZP only (arena_map, adv_c_*, collision LUT), so no bank
   switch is needed in either bank. */
#ifndef ADV_TALL_LOOKUP_H
#define ADV_TALL_LOOKUP_H

#include "game.h"
#include "adv_col_lut.h"

static unsigned char adv_tall_col_lookup(unsigned int wx, unsigned int wy) {
    unsigned char c, r, t;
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

#endif /* ADV_TALL_LOOKUP_H */
