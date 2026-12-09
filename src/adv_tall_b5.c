/* BANK5: Tall-map (64-stride) adventure support — collision + VRAM streaming.
   Tall stages keep vertical mirroring and scroll the full screen via
   scroll(cam_x, cam_y) (no sprite-0 split, no tile HUD).

   The nametable tile area is only 30 rows (rows 30-31 are the attribute
   table), so the vertical cycle is 30 rows: world row w lives at NT row
   (w+3) % 30. To make that cycle exact the tall camera stays tile-aligned
   (cam_y is always a multiple of 8), so the screen always shows exactly 30
   consecutive world rows and no seam row can wrap into view. One row or one
   column is streamed per tile step, which is all a 30x34 resident window
   needs.
   Called from bank 1 through a bank-switch wrapper; reads WRAM/ZP only. */
#include "game.h"
#include "adv_tall_lookup.h"

/* Resident window: 30 rows (the whole NT cycle) x 34 cols (32 + 2 slack). */
#define TALL_WIN_ROWS 30
#define TALL_WIN_COLS 34
/* vram_buf is 96 bytes (main.c). Worst single packet: a split column is
   3+30 tiles + 6 header + 8x4 attr = 68 bytes; a row is 6+34 tiles +
   6+16 attr = 62. Defer (don't advance last_*) when it wouldn't fit.
   The bound reserves one byte for the caller's NT_UPD_EOF terminator so
   the worst packet ending at index 95 never writes vram_buf[96]. */
#define TALL_VBUF_SIZE 96
#define TALL_STREAM_MAX 68

/* adv_col_lut_class (generated, shared with crt0's flat asm table) maps only
   the low nibble of 0x10-tiles. */
/* wx in A/X (__fastcall__), wy lo/hi in zp_sy/zp_st (set by the bank-1 wrapper).
   Body is the shared adv_tall_lookup.h lookup (same source as the fixed-bank
   wrapper in bank_x.c) so the two copies cannot drift. */
unsigned char __fastcall__ fast_adv_col_tall(unsigned int wx) {
    unsigned int wy;
    wy = ((unsigned int)zp_st << 8) | zp_sy;
    return adv_tall_col_lookup(wx, wy);
}

/* Tall attr buffer lives at adv_attrs[0..127]:
   index = nt*64 + arow*8 + acol (arow 0..7, acol 0..7 per NT). */
#define TALL_ATTR(nt, ar, ac) adv_attrs[((unsigned int)(nt) << 6) + ((unsigned int)(ar) << 3) + (ac)]

/* First world row of the resident window. cam_y is tile-aligned and >= 24,
   so this is always the row drawn on the very top scanline. */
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

/* emit_attr: only the newly exposed edge column's 4-wide group needs its
   attr bytes; when scrolling within a group the resident byte is already
   correct (level attrs are static). Groups are NT-aligned, so the seam
   can never split one. */
static unsigned char tall_stream_col(unsigned char *vbuf, unsigned char pos, unsigned char c, unsigned char emit_attr) {
    unsigned char r0, i, nt, R, n1;
    unsigned int base, prow;
    r0 = tall_win_row();
    nt = (c & 32) ? 1 : 0;
    base = nt ? NAMETABLE_B : NAMETABLE_A;
    /* Tiles: one vertical run per NT stretch across the row seam. R counts
       NT rows 0..29 upward (one % to seed, then compare-and-reset), and the
       map pointer strides one 64-byte row per tile. */
    R = (unsigned char)(r0 + ARENA_ROW_OFF);
    while (R >= 30) R = (unsigned char)(R - 30);
    n1 = (unsigned char)(30 - R);
    prow = ((unsigned int)r0 << 6) + c;
    vbuf[pos++] = (unsigned char)((base >> 8) | NT_UPD_VERT);
    vbuf[pos++] = (unsigned char)(((unsigned int)R << 5) + (c & 31));
    vbuf[pos++] = n1;
    for (i = 0; i < n1; i++, prow += 64) {
        vbuf[pos++] = arena_map[prow];
        if (++R == 30) R = 0;
    }
    if (n1 < TALL_WIN_ROWS) {
        unsigned char n2 = (unsigned char)(TALL_WIN_ROWS - n1);
        vbuf[pos++] = (unsigned char)((base >> 8) | NT_UPD_VERT);
        vbuf[pos++] = (unsigned char)(c & 31);
        vbuf[pos++] = n2;
        for (i = 0; i < n2; i++, prow += 64) {
            vbuf[pos++] = arena_map[prow];
            if (++R == 30) R = 0;
        }
    }
    /* Attrs: the 30-row window always covers NT rows 0..29, i.e. attr rows
       0..7 exactly once each, so no dedupe pass is needed. */
    if (emit_attr) {
        unsigned char g = (unsigned char)((c >> 2) & 7);
        for (i = 0; i < 8; i++) {
            vbuf[pos++] = (unsigned char)((((nt ? 0x27C0 : 0x23C0) + ((unsigned int)i << 3)) >> 8) | NT_UPD_HORZ);
            vbuf[pos++] = (unsigned char)((((nt ? 0x27C0 : 0x23C0) + ((unsigned int)i << 3)) & 0xFF) + g);
            vbuf[pos++] = 1;
            vbuf[pos++] = TALL_ATTR(nt, i, g);
        }
    }
    return pos;
}

/* Stream one full world row across the resident column window. */
static unsigned char tall_stream_row(unsigned char *vbuf, unsigned char pos, unsigned char w) {
    unsigned char c0, i, R, ar, c1, n1, nt0;
    unsigned int rowoff;
    /* Fold world row w into the 30-row nametable cycle (supports up to 96 rows). */
    R = (unsigned char)(w + ARENA_ROW_OFF);
    while (R >= 30) R = (unsigned char)(R - 30);
    ar = (unsigned char)(R >> 2);
    c0 = tall_win_col();
    rowoff = (unsigned int)w << 6;
    /* The window crosses at most one 32-col NT seam; split there. */
    c1 = (unsigned char)((c0 & 0xE0) | 31);
    n1 = (unsigned char)(c1 - c0 + 1);
    if (n1 > TALL_WIN_COLS) n1 = TALL_WIN_COLS;
    nt0 = (c0 >> 5) & 1;
    /* Tiles, first NT chunk. */
    vbuf[pos++] = (unsigned char)(((nt0 ? NAMETABLE_B : NAMETABLE_A) >> 8) | NT_UPD_HORZ);
    vbuf[pos++] = (unsigned char)(((unsigned int)R << 5) + (c0 & 31));
    vbuf[pos++] = n1;
    for (i = 0; i < n1; i++) vbuf[pos++] = arena_map[rowoff + (unsigned char)(c0 + i)];
    /* Attrs, first NT chunk (one horizontal run). */
    {
        unsigned char a0 = (unsigned char)((c0 >> 2) & 7);
        unsigned char an = (unsigned char)((((c0 + n1 - 1) >> 2) & 7) - a0 + 1);
        unsigned int abase = (nt0 ? 0x27C0 : 0x23C0) + ((unsigned int)ar << 3) + a0;
        vbuf[pos++] = (unsigned char)((abase >> 8) | NT_UPD_HORZ);
        vbuf[pos++] = (unsigned char)(abase & 0xFF);
        vbuf[pos++] = an;
        for (i = 0; i < an; i++) vbuf[pos++] = TALL_ATTR(nt0, ar, (unsigned char)(a0 + i));
    }
    if (TALL_WIN_COLS > n1) {
        unsigned char c2 = (unsigned char)(c1 + 1);
        unsigned char n2 = (unsigned char)(TALL_WIN_COLS - n1);
        unsigned int abase = (nt0 ? 0x23C0 : 0x27C0) + ((unsigned int)ar << 3);
        unsigned char an2 = (unsigned char)((((c2 + n2 - 1) >> 2) & 7) + 1);
        vbuf[pos++] = (unsigned char)(((nt0 ? NAMETABLE_A : NAMETABLE_B) >> 8) | NT_UPD_HORZ);
        vbuf[pos++] = (unsigned char)((unsigned int)R << 5);
        vbuf[pos++] = n2;
        for (i = 0; i < n2; i++) vbuf[pos++] = arena_map[rowoff + (unsigned char)(c2 + i)];
        vbuf[pos++] = (unsigned char)((abase >> 8) | NT_UPD_HORZ);
        vbuf[pos++] = (unsigned char)(abase & 0xFF);
        vbuf[pos++] = an2;
        for (i = 0; i < an2; i++) vbuf[pos++] = TALL_ATTR((unsigned char)(nt0 ^ 1), ar, i);
    }
    return pos;
}

/* Stream one pending row or column per call (columns win ties on even frames).
   Bounds-checked: if the worst-case packet wouldn't fit, skip this frame and
   retry next frame (last_* untouched) instead of overflowing vbuf.

   Steps exactly one row/column per call toward the camera target. Jumping
   straight to the target would skip rows on diagonal falls: the camera moves
   up to 1 row + 1 column per frame, but a column win on one frame defers the
   row, so the next frame can owe two rows. Emitting only the newest edge
   would leave the middle row stale on screen. One step per call always
   catches up: the camera advances at most one row/column per frame and the
   streamer retires one per frame, alternating axes on diagonal moves. */
unsigned char __fastcall__ tall_stream_b5(unsigned char *vbuf, unsigned char pos) {
    unsigned char cam_col = tall_win_col();
    unsigned char cam_row = tall_win_row();
    if (pos > TALL_VBUF_SIZE - TALL_STREAM_MAX - 1) return pos;
    if (cam_col != adv.last_cam_col && (cam_row == adv.last_cam_row || (frame_cnt & 1) == 0)) {
        unsigned char col, emit;
        /* Right: build the newly exposed right edge. Left: the new left edge.
           Attr bytes go out only when the edge opens a new 4-column group
           ((col&3)==0 right, ==3 left); otherwise the resident byte for that
           group is already correct. */
        if (cam_col > adv.last_cam_col) {
            adv.last_cam_col = (unsigned char)(adv.last_cam_col + 1);
            col = (unsigned char)(adv.last_cam_col + TALL_WIN_COLS - 1);
            if (col >= adv.cols) col = (unsigned char)(adv.cols - 1);
            emit = (unsigned char)((col & 3) == 0);
        } else {
            adv.last_cam_col = (unsigned char)(adv.last_cam_col - 1);
            col = adv.last_cam_col;
            emit = (unsigned char)((col & 3) == 3);
        }
        return tall_stream_col(vbuf, pos, col, emit);
    }
    if (cam_row != adv.last_cam_row) {
        unsigned char w;
        /* Down: the row that just entered at the bottom. Up: the new top row. */
        if (cam_row > adv.last_cam_row) {
            adv.last_cam_row = (unsigned char)(adv.last_cam_row + 1);
            w = (unsigned char)(adv.last_cam_row + TALL_WIN_ROWS - 1);
            if (w >= adv.rows) w = (unsigned char)(adv.rows - 1);
        } else {
            adv.last_cam_row = (unsigned char)(adv.last_cam_row - 1);
            w = adv.last_cam_row;
        }
        return tall_stream_row(vbuf, pos, w);
    }
    return pos;
}
