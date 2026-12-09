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
/* Column emitter with internal budget check: returns `pos` unchanged when the
   packet does not fit (caller leaves last_* untouched and retries). Takes
   r0 from the caller so tall_win_row() runs once per frame, not twice. */
static unsigned char tall_stream_col(unsigned char *vbuf, unsigned char pos, unsigned char c, unsigned char emit_attr, unsigned char r0) {
    unsigned char i, nt, R, n1, size;
    unsigned int base, prow;
    nt = (c & 32) ? 1 : 0;
    base = nt ? NAMETABLE_B : NAMETABLE_A;
    /* Tiles: one vertical run per NT stretch across the row seam. R counts
       NT rows 0..29 upward (one % to seed, then compare-and-reset), and the
       map pointer strides one 64-byte row per tile.
       The VRAM address must carry bit 8 of (R<<5): NT rows 8..29 address
       $21xx/$25xx, and truncating to a byte would alias them onto rows
       0..21 (classic tall-stage drift: floors drawn above the player). */
    R = (unsigned char)(r0 + ARENA_ROW_OFF);
    while (R >= 30) R = (unsigned char)(R - 30);
    n1 = (unsigned char)(30 - R);
    size = (unsigned char)((R == 0 ? 33 : 36) + (emit_attr ? 32 : 0));
    if ((unsigned int)pos + size + 1 > TALL_VBUF_SIZE) return pos;
    prow = ((unsigned int)r0 << 6) + c;
    vbuf[pos++] = (unsigned char)((base >> 8) | ((unsigned int)R >> 3) | NT_UPD_VERT);
    vbuf[pos++] = (unsigned char)(((R & 7) << 5) + (c & 31));
    vbuf[pos++] = n1;
    { const unsigned char *s = &arena_map[prow];
      zp_sx = (unsigned char)(((unsigned int)s) & 0xFF);
      zp_sy = (unsigned char)(((unsigned int)s) >> 8);
      zp_st = (unsigned char)(((unsigned int)vbuf + pos) & 0xFF);
      zp_sa = (unsigned char)(((unsigned int)vbuf + pos) >> 8);
      fast_adv_col_run(n1);
      pos = (unsigned char)(pos + n1);
      R += n1;
      if (R >= 30) R = (unsigned char)(R - 30);
      if (n1 < TALL_WIN_ROWS) {
          unsigned char n2 = (unsigned char)(TALL_WIN_ROWS - n1);
          vbuf[pos++] = (unsigned char)((base >> 8) | NT_UPD_VERT);
          vbuf[pos++] = (unsigned char)(c & 31);
          vbuf[pos++] = n2;
          {
              const unsigned char *s2 = &arena_map[prow + (unsigned int)n1 * 64U];
              zp_sx = (unsigned char)(((unsigned int)s2) & 0xFF);
              zp_sy = (unsigned char)(((unsigned int)s2) >> 8);
              zp_st = (unsigned char)(((unsigned int)vbuf + pos) & 0xFF);
              zp_sa = (unsigned char)(((unsigned int)vbuf + pos) >> 8);
              fast_adv_col_run(n2);
              pos = (unsigned char)(pos + n2);
          }
      } }
    /* Attrs: the 30-row window always covers NT rows 0..29, i.e. attr rows
       0..7 exactly once each, so no dedupe pass is needed. */
    if (emit_attr) {
        unsigned char g = (unsigned char)((c >> 2) & 7);
        const unsigned char *sa = &adv_attrs[((unsigned int)nt << 6) + g];
        for (i = 0; i < 8; i++, sa += 8) {
            vbuf[pos++] = (unsigned char)((((nt ? 0x27C0 : 0x23C0) + ((unsigned int)i << 3)) >> 8) | NT_UPD_HORZ);
            vbuf[pos++] = (unsigned char)((((nt ? 0x27C0 : 0x23C0) + ((unsigned int)i << 3)) & 0xFF) + g);
            vbuf[pos++] = 1;
            vbuf[pos++] = *sa;
        }
    }
    return pos;
}

/* Row emitter with internal budget check (see column emitter). Takes c0 from
   the caller so tall_win_col() runs once per frame. Layout is computed once,
   budgeted, then emitted — no separate size pass. */
static unsigned char tall_stream_row(unsigned char *vbuf, unsigned char pos, unsigned char w, unsigned char c0) {
    unsigned char R, ar, c1, n1, nt0, a0, an, n2, an2, size;
    unsigned int rowoff;
    /* Fold world row w into the 30-row nametable cycle (supports up to 96 rows). */
    R = (unsigned char)(w + ARENA_ROW_OFF);
    while (R >= 30) R = (unsigned char)(R - 30);
    ar = (unsigned char)(R >> 2);
    rowoff = (unsigned int)w << 6;
    /* The window crosses at most one 32-col NT seam; split there. */
    c1 = (unsigned char)((c0 & 0xE0) | 31);
    n1 = (unsigned char)(c1 - c0 + 1);
    if (n1 > TALL_WIN_COLS) n1 = TALL_WIN_COLS;
    nt0 = (c0 >> 5) & 1;
    a0 = (unsigned char)((c0 >> 2) & 7);
    an = (unsigned char)(((((c0 + n1 - 1) >> 2) & 7) - a0 + 1));
    if (TALL_WIN_COLS > n1) {
        unsigned char c2 = (unsigned char)(c1 + 1);
        n2 = (unsigned char)(TALL_WIN_COLS - n1);
        an2 = (unsigned char)(((((c2 + n2 - 1) >> 2) & 7) + 1));
        size = (unsigned char)(3 + n1 + 3 + an + 3 + n2 + 3 + an2);
    } else {
        n2 = 0; an2 = 0;
        size = (unsigned char)(3 + n1 + 3 + an);
    }
    if ((unsigned int)pos + size + 1 > TALL_VBUF_SIZE) return pos;
    /* Tiles, first NT chunk. The address must carry bit 8 of (R<<5):
       NT rows 8..29 live at $21xx/$25xx (see tall_stream_col). */
    vbuf[pos++] = (unsigned char)(((nt0 ? NAMETABLE_B : NAMETABLE_A) >> 8) | ((unsigned int)R >> 3) | NT_UPD_HORZ);
    vbuf[pos++] = (unsigned char)(((R & 7) << 5) + (c0 & 31));
    vbuf[pos++] = n1;
    zp_sx = (unsigned char)(((unsigned int)&arena_map[rowoff + c0]) & 0xFF);
    zp_sy = (unsigned char)(((unsigned int)&arena_map[rowoff + c0]) >> 8);
    zp_st = (unsigned char)(((unsigned int)vbuf + pos) & 0xFF);
    zp_sa = (unsigned char)(((unsigned int)vbuf + pos) >> 8);
    fast_adv_copy_run(n1);
    pos = (unsigned char)(pos + n1);
    /* Attrs, first NT chunk (one horizontal run). */
    {
        unsigned char a0 = (unsigned char)((c0 >> 2) & 7);
        unsigned char an = (unsigned char)((((c0 + n1 - 1) >> 2) & 7) - a0 + 1);
        unsigned int abase = (nt0 ? 0x27C0 : 0x23C0) + ((unsigned int)ar << 3) + a0;
        vbuf[pos++] = (unsigned char)((abase >> 8) | NT_UPD_HORZ);
        vbuf[pos++] = (unsigned char)(abase & 0xFF);
        vbuf[pos++] = an;
        zp_sx = (unsigned char)(((unsigned int)adv_attrs + ((unsigned int)nt0 << 6) + ((unsigned int)ar << 3) + a0) & 0xFF);
        zp_sy = (unsigned char)(((unsigned int)adv_attrs + ((unsigned int)nt0 << 6) + ((unsigned int)ar << 3) + a0) >> 8);
        zp_st = (unsigned char)(((unsigned int)vbuf + pos) & 0xFF);
        zp_sa = (unsigned char)(((unsigned int)vbuf + pos) >> 8);
        fast_adv_copy_run(an);
        pos = (unsigned char)(pos + an);
    }
    if (TALL_WIN_COLS > n1) {
        unsigned char c2 = (unsigned char)(c1 + 1);
        unsigned char n2 = (unsigned char)(TALL_WIN_COLS - n1);
        unsigned int abase = (nt0 ? 0x23C0 : 0x27C0) + ((unsigned int)ar << 3);
        unsigned char an2 = (unsigned char)((((c2 + n2 - 1) >> 2) & 7) + 1);
        vbuf[pos++] = (unsigned char)(((nt0 ? NAMETABLE_A : NAMETABLE_B) >> 8) | ((unsigned int)R >> 3) | NT_UPD_HORZ);
        vbuf[pos++] = (unsigned char)((R & 7) << 5);
        vbuf[pos++] = n2;
        zp_sx = (unsigned char)(((unsigned int)&arena_map[rowoff + c2]) & 0xFF);
        zp_sy = (unsigned char)(((unsigned int)&arena_map[rowoff + c2]) >> 8);
        zp_st = (unsigned char)(((unsigned int)vbuf + pos) & 0xFF);
        zp_sa = (unsigned char)(((unsigned int)vbuf + pos) >> 8);
        fast_adv_copy_run(n2);
        pos = (unsigned char)(pos + n2);
        vbuf[pos++] = (unsigned char)((abase >> 8) | NT_UPD_HORZ);
        vbuf[pos++] = (unsigned char)(abase & 0xFF);
        vbuf[pos++] = an2;
        zp_sx = (unsigned char)(((unsigned int)adv_attrs + ((unsigned int)(nt0 ^ 1) << 6) + ((unsigned int)ar << 3)) & 0xFF);
        zp_sy = (unsigned char)(((unsigned int)adv_attrs + ((unsigned int)(nt0 ^ 1) << 6) + ((unsigned int)ar << 3)) >> 8);
        zp_st = (unsigned char)(((unsigned int)vbuf + pos) & 0xFF);
        zp_sa = (unsigned char)(((unsigned int)vbuf + pos) >> 8);
        fast_adv_copy_run(an2);
        pos = (unsigned char)(pos + an2);
    }
    return pos;
}

/* Exact packet sizes (headers + tiles + attrs) so the scheduler can budget
   real bytes instead of the 68-byte worst case. Must match the emitters
   below: columns are one/two vertical runs (33 or 36 bytes) plus 32 attr
   bytes on a group edge; rows are two horizontal runs plus their attr runs. */
static unsigned char tall_col_packet_size(unsigned char emit, unsigned char r0) {
    unsigned char R = (unsigned char)(r0 + ARENA_ROW_OFF);
    while (R >= 30) R = (unsigned char)(R - 30);
    return (unsigned char)((R == 0 ? 33 : 36) + (emit ? 32 : 0));
}

static unsigned char tall_row_packet_size(unsigned char w, unsigned char c0) {
    unsigned char R = (unsigned char)(w + ARENA_ROW_OFF);
    unsigned char c1, n1, a0, an, size;
    while (R >= 30) R = (unsigned char)(R - 30);
    c1 = (unsigned char)((c0 & 0xE0) | 31);
    n1 = (unsigned char)(c1 - c0 + 1);
    if (n1 > TALL_WIN_COLS) n1 = TALL_WIN_COLS;
    a0 = (unsigned char)((c0 >> 2) & 7);
    an = (unsigned char)(((((unsigned char)(c0 + n1 - 1) >> 2) & 7) - a0 + 1));
    size = (unsigned char)(3 + n1 + 3 + an);
    if (n1 < TALL_WIN_COLS) {
        unsigned char c2 = (unsigned char)(c1 + 1);
        unsigned char n2 = (unsigned char)(TALL_WIN_COLS - n1);
        unsigned char an2 = (unsigned char)(((((unsigned char)(c2 + n2 - 1) >> 2) & 7) + 1));
        size = (unsigned char)(size + 3 + n2 + 3 + an2);
    }
    return size;
}

/* Stream one pending row or column per call (columns win ties on even frames).
   Bounds-checked with exact packet sizes (not the 68-byte worst case) so a
   row still fits when the crack queue left a few bytes in vbuf.
   Skipped packets (vbuf full) leave last_* untouched and retry next frame.

   Exactly one packet per call keeps the NMI flush small: a two-packet unit
   costs up to ~95 bytes of vblank time every scrolling frame, which tips an
   already-full frame budget into a permanent overrun stutter. */
unsigned char __fastcall__ tall_stream_b5(unsigned char *vbuf, unsigned char pos) {
    unsigned char cam_col = tall_win_col();
    unsigned char cam_row = tall_win_row();
    unsigned char r0 = cam_row;
    unsigned char nc, col, emit, npos;
    unsigned char nr, w;
    if (cam_col != adv.last_cam_col && (cam_row == adv.last_cam_row || (frame_cnt & 1) == 0)) {
        /* Right: build the newly exposed right edge. Left: the new left edge.
           Attr bytes go out only when the edge opens a new 4-column group
           ((col&3)==0 right, ==3 left); otherwise the resident byte for that
           group is already correct. Budget is checked inside the emitter;
           last_* advances only on success. */
        if (cam_col > adv.last_cam_col) {
            nc = (unsigned char)(adv.last_cam_col + 1);
            col = (unsigned char)(nc + TALL_WIN_COLS - 1);
            if (col >= adv.cols) col = (unsigned char)(adv.cols - 1);
            emit = (unsigned char)((col & 3) == 0);
        } else {
            nc = (unsigned char)(adv.last_cam_col - 1);
            col = nc;
            emit = (unsigned char)((col & 3) == 3);
        }
        npos = tall_stream_col(vbuf, pos, col, emit, r0);
        if (npos != pos) adv.last_cam_col = nc;
        return npos;
    }
    if (cam_row != adv.last_cam_row) {
        /* Down: the row that just entered at the bottom. Up: the new top row. */
        if (cam_row > adv.last_cam_row) {
            nr = (unsigned char)(adv.last_cam_row + 1);
            w = (unsigned char)(nr + TALL_WIN_ROWS - 1);
            if (w >= adv.rows) w = (unsigned char)(adv.rows - 1);
        } else {
            nr = (unsigned char)(adv.last_cam_row - 1);
            w = nr;
        }
        npos = tall_stream_row(vbuf, pos, w, cam_col);
        if (npos != pos) adv.last_cam_row = nr;
        return npos;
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
    scroll(scx, scy);
}
