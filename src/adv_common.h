/* Shared Adventure helpers used by both the BANK1 state machine
   (src/adventure.c) and the BANK5 actor code (src/adv_actors_b5.c).

   These are macros, not functions: the two banks cannot share a function body
   without a bank switch, and on flat stages the frame is right at the NMI
   budget (a call per sprite per frame overflowed it and halved the game
   speed). */
#ifndef ADV_COMMON_H
#define ADV_COMMON_H

#include "game.h"

/* World->screen clipping: 255 hides the sprite (OAM y=255 is offscreen).
   Unsigned wrap makes one subtraction cover both the underflow and the
   range check. All call-site args are side-effect-free. */
#define adv_clip_sx(wx, camx) ((unsigned int)((wx) - (camx)) > 255U ? 255 : (unsigned char)((wx) - (camx)))
#define adv_clip_sy(wy, camy) ((unsigned int)((wy) - (camy)) >= 240U ? 255 : (unsigned char)((wy) - (camy)))

/* Claim the first free particle slot. Touches only WRAM/ZP, so any bank that
   can see the adventure state can run it. BANK1 wraps this in one function
   (it spawns particles ~15x per frame and cannot afford the inlining); BANK5
   has four call sites and uses the macro directly. */
#define ADV_SPAWN_PARTICLE(wx, wy, tile, pal) do { \
    unsigned char adv_pi; \
    for (adv_pi = 0; adv_pi < MAX_PARTICLES; adv_pi++) { \
        if (pt_tmr[adv_pi] == 0) { \
            pt_tmr[adv_pi] = 12; \
            adv_pwx[adv_pi] = (wx); \
            adv_pwy[adv_pi] = (wy); \
            pt_x[adv_pi] = adv_clip_sx((wx), adv.cam_x); \
            pt_y[adv_pi] = adv_clip_sy((wy), adv.cam_y); \
            pt_tile[adv_pi] = (tile); \
            pt_pal[adv_pi] = (pal); \
            break; \
        } \
    } \
} while (0)

/* Tile collision query. The tall lookup reads WRAM/ZP only and lives in
   BANK5; flat collision is the crt0 asm fast path in BANK1.

   Define ADV_COL_IN_BANK5 before including this header from BANK5 code, where
   the tall helper is local and only the flat path needs the fixed-bank
   wrapper. Everywhere else the tall lookup itself needs the wrapper. */
#ifdef ADV_COL_IN_BANK5
#define adv_spawn_particle(wx, wy, tile, pal) ADV_SPAWN_PARTICLE(wx, wy, tile, pal)
#define ADV_FLAT_COL(wx, wy) bank_adv_col((unsigned int)(wx), (unsigned int)(wy), 0)
#define adv_col_at(wx, wy) ((adv.rows > 26) \
    ? (zp_sy = (unsigned char)(wy), zp_st = (unsigned char)((unsigned int)(wy) >> 8), fast_adv_col_tall((unsigned int)(wx))) \
    : ADV_FLAT_COL(wx, wy))
#else
/* BANK1: fast_adv_col is linked into this bank, so call it directly. */
#define adv_col_at(wx, wy) ((adv.rows > 26) \
    ? bank_adv_col((unsigned int)(wx), (unsigned int)(wy), 1) \
    : (zp_sy = (unsigned char)(wy), fast_adv_col((unsigned int)(wx))))
#endif

#endif /* ADV_COMMON_H */
