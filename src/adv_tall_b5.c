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
unsigned char __fastcall__ tall_win_row_b5(void) {
    zp_st = (unsigned char)((adv.cam_y >> 3) - ARENA_ROW_OFF);
    if (zp_st + TALL_WIN_ROWS > adv.rows) {
        zp_st = (adv.rows <= TALL_WIN_ROWS) ? 0 : (unsigned char)(adv.rows - TALL_WIN_ROWS);
    }
    return zp_st;
}
#define tall_win_row() tall_win_row_b5()
#define tall_win_col() ((unsigned char)(adv.cam_x >> 3))

/* Stream at most ONE pending axis (column OR row) per frame so diagonal
   movement never spikes both CPU and NMI VRAM upload in the same frame.
   Row (Y) has 0-tile slack while Column (X) has 2-tile (16px) slack, so
   prioritize pending Y whenever X is still comfortably within its slack
   window — eliminating 1-frame vertical scroll clamp stalls on diagonal jumps! */
unsigned char __fastcall__ tall_stream_b5(unsigned char pos) {
    static unsigned char pos_s, cam_col, cam_row, need_c, need_r, nc, col, npos, nr, w;
    static unsigned int lox_s;
    pos_s = pos;
    cam_col = tall_win_col();
    cam_row = tall_win_row();
    need_c = (cam_col != adv.last_cam_col);
    need_r = (cam_row != adv.last_cam_row);
    if (!need_c && !need_r) return pos_s;
    lox_s = (unsigned int)adv.last_cam_col << 3;
    if (need_r && (!need_c || (adv.cam_x >= lox_s && adv.cam_x <= lox_s + 16))) {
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
        npos = fast_tall_stream_row_b5(pos_s);
        if (npos != pos_s) {
            adv.last_cam_row = nr;
            pos_s = npos;
        }
        return pos_s;
    }
    if (need_c) {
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
        npos = fast_tall_stream_col_b5(pos_s);
        if (npos != pos_s) {
            adv.last_cam_col = nc;
            pos_s = npos;
        }
    }
    return pos_s;
}

/* tall_store_scroll_b5() is implemented in pure 6502 ASM in crt0.s (BANK5, ~70 cyc). */
