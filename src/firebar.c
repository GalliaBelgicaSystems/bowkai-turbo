#include "game.h"

/* Fixed PRG3 bank: shared rotating-firebar arm table. Both the bank-1 step
   (src/adventure.c) and the bank-2 draw (src/bank2.c) read it directly;
   PRG3 is always mapped so no bank switch is needed. All firebar math is
   inline at the call sites (which have room); a helper function here would
   not fit in PRG3 alongside the table.
   Must match tools/adv_gen/validator.py exactly:
   - tick advances by speed per frame (1 = 256f/rev, 2 = 128f/rev, 4 = 64f/rev)
   - phase = (phase0 + (tick >> 3)) & 31; fixed 24px arm
   - a single ball sits at the arm tip: it is both drawn and collided
     against, with the same forgiving box as the sawblade. The box matches
     the drawn 8x8 sprite exactly in x and is ~2px forgiving on each side
     in y. The pivot tile in the map anchors the arm visually. The validator
     models the same hitbox. */

/* Baked arm offsets: (cos*24)//128 for 32 steps; sin = table[(phase+8)&31]. */
const signed char fb_off[32] = {
    23, 23, 21, 19, 16, 13, 9, 4,
    0, -5, -10, -14, -17, -20, -22, -24,
    -24, -24, -22, -20, -17, -14, -10, -5,
    0, 4, 9, 13, 16, 19, 21, 23
};
