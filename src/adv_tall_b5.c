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

/* Precomputed (w + ARENA_ROW_OFF) % 30 for world rows 0..95. */
static const unsigned char tall_nt_row[96] = {
     3,  4,  5,  6,  7,  8,  9, 10, 11, 12, 13, 14, 15, 16, 17, 18,
    19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29,  0,  1,  2,  3,  4,
     5,  6,  7,  8,  9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20,
    21, 22, 23, 24, 25, 26, 27, 28, 29,  0,  1,  2,  3,  4,  5,  6,
     7,  8,  9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22,
    23, 24, 25, 26, 27, 28, 29,  0,  1,  2,  3,  4,  5,  6,  7,  8
};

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

/* Column emitter with internal budget check: returns `pos` unchanged when the
   packet does not fit (caller leaves last_* untouched and retries). */
static unsigned char tall_stream_col(unsigned char *vbuf, unsigned char pos, unsigned char c, unsigned char r0) {
    unsigned char nt, R, n1, size, sh;
    unsigned int base, prow;
    sh = (adv.cols > 64) ? 7 : 6;
    nt = (c & 32) ? 1 : 0;
    base = nt ? NAMETABLE_B : NAMETABLE_A;
    R = tall_nt_row[r0];
    n1 = (unsigned char)(30 - R);
    size = (R == 0) ? 33 : 36;
    if (adv.cols > 64 && ((c & 3) == 0 || (c & 3) == 3)) size += 24;
    if ((unsigned int)pos + size + 1 > TALL_VBUF_SIZE) return pos;
    prow = ((unsigned int)r0 << sh) + c;
    vbuf[pos++] = (unsigned char)((base >> 8) | ((unsigned int)R >> 3) | NT_UPD_VERT);
    vbuf[pos++] = (unsigned char)(((R & 7) << 5) + (c & 31));
    vbuf[pos++] = n1;
    {
        const unsigned char *s = &arena_map[prow];
        zp_sx = (unsigned char)(((unsigned int)s) & 0xFF);
        zp_sy = (unsigned char)(((unsigned int)s) >> 8);
        zp_st = (unsigned char)(((unsigned int)vbuf + pos) & 0xFF);
        zp_sa = (unsigned char)(((unsigned int)vbuf + pos) >> 8);
        fast_adv_col_run(n1);
        pos = (unsigned char)(pos + n1);
        if (n1 < TALL_WIN_ROWS) {
            unsigned char n2 = (unsigned char)(TALL_WIN_ROWS - n1);
            const unsigned char *s2 = &arena_map[prow + ((unsigned int)n1 << sh)];
            vbuf[pos++] = (unsigned char)((base >> 8) | NT_UPD_VERT);
            vbuf[pos++] = (unsigned char)(c & 31);
            vbuf[pos++] = n2;
            zp_sx = (unsigned char)(((unsigned int)s2) & 0xFF);
            zp_sy = (unsigned char)(((unsigned int)s2) >> 8);
            zp_st = (unsigned char)(((unsigned int)vbuf + pos) & 0xFF);
            zp_sa = (unsigned char)(((unsigned int)vbuf + pos) >> 8);
            fast_adv_col_run(n2);
            pos = (unsigned char)(pos + n2);
        }
    }
    if (adv.cols > 64 && ((c & 3) == 0 || (c & 3) == 3)) {
        unsigned char acol = (c & 31) >> 2;
        unsigned int aadr = (nt ? 0x27C0 : 0x23C0) + acol;
        unsigned char ar;
        for (ar = 0; ar < 8; ar++) {
            unsigned int aa = aadr + ((unsigned int)ar << 3);
            vbuf[pos++] = (unsigned char)(aa >> 8);
            vbuf[pos++] = (unsigned char)(aa & 0xFF);
            vbuf[pos++] = adv_attrs[((unsigned int)ar << 6) + (c >> 2)];
        }
    }
    return pos;
}

/* Row emitter with internal budget check (see column emitter). */
static unsigned char tall_stream_row(unsigned char *vbuf, unsigned char pos, unsigned char w, unsigned char c0) {
    unsigned char R, c1, n1, nt0, win_cols, n2, size;
    unsigned int rowoff;
    R = tall_nt_row[w];
    rowoff = (unsigned int)w << ((adv.cols > 64) ? 7 : 6);
    win_cols = (c0 < adv.cols) ? (unsigned char)(adv.cols - c0) : 0;
    if (win_cols == 0) return pos;
    if (win_cols > TALL_WIN_COLS) win_cols = TALL_WIN_COLS;
    /* The window crosses at most one 32-col NT seam; split there. */
    c1 = (unsigned char)((c0 & 0xE0) | 31);
    n1 = (unsigned char)(c1 - c0 + 1);
    if (n1 > win_cols) n1 = win_cols;
    n2 = (unsigned char)(win_cols - n1);
    nt0 = (c0 >> 5) & 1;
    size = (n2 > 0) ? (unsigned char)(6 + win_cols) : (unsigned char)(3 + n1);
    if ((unsigned int)pos + size + 1 > TALL_VBUF_SIZE) return pos;
    /* Tiles, first NT chunk. The address must carry bit 8 of (R<<5):
       NT rows 8..29 live at $21xx/$25xx. */
    vbuf[pos++] = (unsigned char)(((nt0 ? NAMETABLE_B : NAMETABLE_A) >> 8) | ((unsigned int)R >> 3) | NT_UPD_HORZ);
    vbuf[pos++] = (unsigned char)(((R & 7) << 5) + (c0 & 31));
    vbuf[pos++] = n1;
    zp_sx = (unsigned char)(((unsigned int)&arena_map[rowoff + c0]) & 0xFF);
    zp_sy = (unsigned char)(((unsigned int)&arena_map[rowoff + c0]) >> 8);
    zp_st = (unsigned char)(((unsigned int)vbuf + pos) & 0xFF);
    zp_sa = (unsigned char)(((unsigned int)vbuf + pos) >> 8);
    fast_adv_copy_run(n1);
    pos = (unsigned char)(pos + n1);
    if (n2 > 0) {
        unsigned char c2 = (unsigned char)(c1 + 1);
        vbuf[pos++] = (unsigned char)(((nt0 ? NAMETABLE_A : NAMETABLE_B) >> 8) | ((unsigned int)R >> 3) | NT_UPD_HORZ);
        vbuf[pos++] = (unsigned char)((R & 7) << 5);
        vbuf[pos++] = n2;
        zp_sx = (unsigned char)(((unsigned int)&arena_map[rowoff + c2]) & 0xFF);
        zp_sy = (unsigned char)(((unsigned int)&arena_map[rowoff + c2]) >> 8);
        zp_st = (unsigned char)(((unsigned int)vbuf + pos) & 0xFF);
        zp_sa = (unsigned char)(((unsigned int)vbuf + pos) >> 8);
        fast_adv_copy_run(n2);
        pos = (unsigned char)(pos + n2);
    }
    return pos;
}

/* Stream pending column and/or row per call (both fit in vram_buf together
   since attribute tables are static). Bounds-checked inside each emitter;
   skipped packets leave last_* untouched and retry next frame. */
unsigned char __fastcall__ tall_stream_b5(unsigned char *vbuf, unsigned char pos) {
    unsigned char cam_col = tall_win_col();
    unsigned char cam_row = tall_win_row();
    unsigned char nc, col, npos;
    unsigned char nr, w;
    if (cam_col != adv.last_cam_col) {
        if (cam_col > adv.last_cam_col) {
            nc = (unsigned char)(adv.last_cam_col + 1);
            col = (unsigned char)(nc + TALL_WIN_COLS - 1);
            if (col >= adv.cols) col = (unsigned char)(adv.cols - 1);
        } else {
            nc = (unsigned char)(adv.last_cam_col - 1);
            col = nc;
        }
        npos = tall_stream_col(vbuf, pos, col, adv.last_cam_row);
        if (npos != pos) {
            adv.last_cam_col = nc;
            pos = npos;
        }
    }
    if (cam_row != adv.last_cam_row) {
        if (cam_row > adv.last_cam_row) {
            nr = (unsigned char)(adv.last_cam_row + 1);
            w = (unsigned char)(nr + TALL_WIN_ROWS - 1);
            if (w >= adv.rows) w = (unsigned char)(adv.rows - 1);
        } else {
            nr = (unsigned char)(adv.last_cam_row - 1);
            w = nr;
        }
        npos = tall_stream_row(vbuf, pos, w, adv.last_cam_col);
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
