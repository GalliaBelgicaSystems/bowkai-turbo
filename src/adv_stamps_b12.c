#include "game.h"

/* Bank 12: Adventure JSON Custom Stamp & Horizon Scenery Overlay Stream.
   Runs once per stage load inside adv_decode_rle_fixed (with PPU off).
   Uses file-scope scratch in regular BSS ($0750+, 0 ADV_BSS bytes) so the
   per-tile inner loop has zero C-stack overhead. */

#define ADV_OV_STAMPS
#include "adv_overrides.h"

extern unsigned char brk_active;
extern signed char   brk_vy[MAX_BRK_DEBRIS];

static unsigned char b12_i, b12_op, b12_px, b12_py, b12_fl, b12_t0, b12_t1;
static unsigned char b12_tall, b12_sh, b12_r, b12_bit;
static unsigned int  b12_off, b12_cnt, b12_idx;

static void __fastcall__ adv_cst_put_b12(unsigned char tid) {
    if (b12_px >= adv.cols || b12_py >= adv.rows) return;
    b12_idx = ADV_ROW_OFF(b12_py, adv.rows, adv.cols) + b12_px;
    if (!(b12_fl & 0x80) && arena_map[b12_idx] != TILE_EMPTY) return;
    arena_map[b12_idx] = tid;
    if (b12_tall) {
        b12_r = (unsigned char)((b12_py + ARENA_ROW_OFF) % 30);
        b12_bit = (unsigned char)(((b12_r & 2) << 1) | (b12_px & 2));
        if (adv.cols > 64) b12_idx = (((unsigned int)(b12_r >> 2) & 7) << 6) | (b12_px >> 2);
        else b12_idx = (((unsigned int)(b12_r >> 2) & 7) << 3) | ((b12_px & 31) >> 2) | ((b12_px & 32) ? 64 : 0);
    } else {
        b12_r = (unsigned char)(b12_py + ARENA_ROW_OFF);
        b12_bit = (unsigned char)(((b12_r & 2) << 1) | (b12_px & 2));
        b12_idx = (((unsigned int)b12_r >> 2) << 6) | (b12_px >> 2);
    }
    adv_attrs[b12_idx] = (unsigned char)((adv_attrs[b12_idx] & ~(3 << b12_bit)) | ((b12_fl & 3) << b12_bit));
}

void adv_apply_custom_stamps_b12(void) {
    brk_active = 0;
    for (b12_i = 0; b12_i < MAX_BRK_DEBRIS; b12_i++) brk_vy[b12_i] = 127;
    if (adv.stage >= ADV_STAGE_COUNT) return;
    b12_op = (unsigned char)((adv.stage << 1) | (adv.zone ? 1 : 0));
    b12_off = adv_cst_off[b12_op];
    if (!b12_off) return;
    b12_tall = (adv.rows > 26);
    b12_sh = b12_tall ? ((adv.cols > 64) ? 7 : 6) : 8;
    for (;;) {
        b12_op = adv_cst_stream[b12_off++];
        if (!b12_op) break;
        b12_px = adv_cst_stream[b12_off++];
        b12_py = adv_cst_stream[b12_off++];
        b12_fl = adv_cst_stream[b12_off++];
        if (b12_op & 0x80) {
            b12_cnt = (unsigned int)(b12_op & 0x7F);
            b12_t0 = adv_cst_stream[b12_off++];
            b12_t1 = adv_cst_stream[b12_off++];
            while (b12_cnt--) {
                adv_cst_put_b12(b12_t0);
                b12_px++;
                adv_cst_put_b12(b12_t1);
                b12_px++;
            }
        } else {
            b12_cnt = (unsigned int)b12_op;
            while (b12_cnt--) {
                adv_cst_put_b12(adv_cst_stream[b12_off++]);
                b12_px++;
            }
        }
    }
}
