/* BANK5: Tall-map (64-stride) adventure VRAM streaming & gated scroll.
   Tall stages keep vertical mirroring and scroll the full screen via
   scroll(cam_x, cam_y) (no sprite-0 split, no tile HUD).

   The nametable tile area is only 30 rows (rows 30-31 are the attribute
   table), so the vertical cycle is 30 rows: world row w lives at NT row
   (w+3) % 30. Tall stage attributes are static and <= 64 cols wide, so
   adv_draw_init_tall_b2() uploads the full 128-byte attribute tables once
   at stage load; the streamer only emits tile runs.
   Called from bank 1 through a bank-switch wrapper; reads WRAM/ZP only. */
#include "game.h"

/* Resident window: 30 rows (the whole NT cycle) x 34 cols (32 + 2 slack). */
#define TALL_WIN_ROWS 30
#define TALL_WIN_COLS 34
/* vram_buf is 96 bytes (main.c). Without attribute writes, the worst
   column packet is 36 bytes and the worst row packet is 40 bytes, so both
   fit together in one frame (76 + 1 EOF = 77 <= 96). */
#define TALL_VBUF_SIZE 96

extern unsigned char __fastcall__ fast_tall_stream_col_b5(unsigned char pos);
extern unsigned char __fastcall__ fast_tall_stream_row_b5(unsigned char pos);

/* First world row of the resident window. */
static unsigned char tall_win_row(void) {
    unsigned char r0 = (unsigned char)((adv.cam_y >> 3) - ARENA_ROW_OFF);
    if (r0 + TALL_WIN_ROWS > adv.rows) {
        r0 = (adv.rows <= TALL_WIN_ROWS) ? 0 : (unsigned char)(adv.rows - TALL_WIN_ROWS);
    }
    return r0;
}
static unsigned char tall_win_col(void) {
    return (unsigned char)(adv.cam_x >> 3);
}

/* Stream at most ONE pending axis (column OR row) per frame so diagonal
   movement never spikes both CPU and NMI VRAM upload in the same frame.
   When both are pending, alternate even/odd frames; camera moves <= 4px/f
   (1 tile / 2 frames) so alternating keeps up seamlessly with zero stall. */
unsigned char __fastcall__ tall_stream_b5(unsigned char *vbuf, unsigned char pos) {
    unsigned char cam_col = tall_win_col();
    unsigned char cam_row = tall_win_row();
    unsigned char need_c = (cam_col != adv.last_cam_col);
    unsigned char need_r = (cam_row != adv.last_cam_row);
    unsigned char nc, col, npos;
    unsigned char nr, w;
    (void)vbuf;
    if (!need_c && !need_r) return pos;
    if (need_c && (!need_r || (frame_cnt & 1) == 0)) {
        if (cam_col > adv.last_cam_col) {
            nc = (unsigned char)(adv.last_cam_col + 1);
            col = (unsigned char)(nc + TALL_WIN_COLS - 1);
            if (col >= adv.cols) col = (unsigned char)(adv.cols - 1);
        } else {
            nc = (unsigned char)(adv.last_cam_col - 1);
            col = nc;
        }
        zp_px = col;
        zp_py = adv.last_cam_row;
        npos = fast_tall_stream_col_b5(pos);
        if (npos != pos) {
            adv.last_cam_col = nc;
            pos = npos;
        }
        return pos;
    }
    if (need_r) {
        if (cam_row > adv.last_cam_row) {
            nr = (unsigned char)(adv.last_cam_row + 1);
            w = (unsigned char)(nr + TALL_WIN_ROWS - 1);
            if (w >= adv.rows) w = (unsigned char)(adv.rows - 1);
        } else {
            nr = (unsigned char)(adv.last_cam_row - 1);
            w = nr;
        }
        zp_px = adv.last_cam_col;
        zp_py = w;
        npos = fast_tall_stream_row_b5(pos);
        if (npos != pos) {
            adv.last_cam_row = nr;
            pos = npos;
        }
    }
    return pos;
}

/* Gated scroll store (BANK5: called at the end of bank_adv_work while bank 5
   is mapped; fixed main.c only calls scroll() for banners/menus now).
   Clamp the fine camera into the resident window instead of snapping to
   it: displayed rows [S/8-3, S/8+26] must lie inside resident
   [last, last+30), i.e. floor(S/8) == last+3 for Y (X has slack: 34
   resident cols vs 32 shown). In sync this equals the raw camera (smooth);
   when the streamer deferred, the display waits instead of showing
   wrapped stale rows. last_cam only advances on emitted units. */
void tall_store_scroll_b5(void) {
    unsigned int scx = adv.cam_x, scy = adv.cam_y;
    unsigned int lox = (unsigned int)adv.last_cam_col << 3;
    unsigned int loy = ((unsigned int)adv.last_cam_row + ARENA_ROW_OFF) << 3;
    if (scx < lox) scx = lox;
    if (scx > lox + 23) scx = lox + 23;
    if (scy < loy) scy = loy;
    if (scy > loy + 7) scy = loy + 7;
    if (shake_tmr > 0) {
        scx = (shake_tmr & 2) ? scx + 2 : (scx >= 2 ? scx - 2 : 0);
        scy = (shake_tmr & 1) ? scy + 2 : (scy >= 2 ? scy - 2 : 0);
    }
    /* neslib scroll() only handles y in 0..479 (single -240 subtract); tall
       stages up to 96 rows reach scy=552, so wrap modulo 480 (2 NT heights). */
    while (scy >= 480) scy -= 480;
    scroll(scx, scy);
}
